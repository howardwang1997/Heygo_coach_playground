"""Workflow Executor

Executes multi-agent workflows in dependency order.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from config.models import ModelConfig, load_model_configs
from database.models import Workflow, AgentNode, RunLog
from database.connection import session_scope
from .base import Agent, AgentResult


@dataclass
class ExecutionContext:
    """Context for a workflow execution run."""
    run_id: str
    workflow_id: int
    variables: dict[str, Any] = field(default_factory=dict)
    results: dict[str, AgentResult] = field(default_factory=dict)
    logs: list[RunLog] = field(default_factory=list)


class WorkflowExecutor:
    """Executes multi-agent workflows."""

    def __init__(self):
        self.model_configs = load_model_configs()

    def get_execution_order(self, workflow: Workflow) -> list[str]:
        """Determine the order to execute nodes based on edges.

        Uses topological sort to respect dependencies.

        Args:
            workflow: Workflow with nodes and edges

        Returns:
            List of node IDs in execution order
        """
        nodes = workflow.nodes
        edges = workflow.edges

        # Build adjacency list and in-degree count
        node_ids = [n["id"] for n in nodes]
        in_degree = {node_id: 0 for node_id in node_ids}
        adjacency = {node_id: [] for node_id in node_ids}

        for edge in edges:
            source = edge.get("source")
            target = edge.get("target")
            if source in adjacency and target in in_degree:
                adjacency[source].append(target)
                in_degree[target] += 1

        # Topological sort (Kahn's algorithm)
        queue = [node_id for node_id, degree in in_degree.items() if degree == 0]
        order = []

        while queue:
            node_id = queue.pop(0)
            order.append(node_id)

            for neighbor in adjacency.get(node_id, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        return order

    def get_upstream_nodes(self, workflow: Workflow, node_id: str) -> list[str]:
        """Get all nodes that feed into the given node.

        Args:
            workflow: Workflow with edges
            node_id: Target node ID

        Returns:
            List of upstream node IDs
        """
        edges = workflow.edges
        return [e["source"] for e in edges if e.get("target") == node_id]

    def execute(
        self,
        workflow: Workflow,
        agent_nodes: list[AgentNode],
        raw_data: Any = None,
        user_input: str = ""
    ) -> ExecutionContext:
        """Execute a complete workflow.

        Args:
            workflow: Workflow definition
            agent_nodes: List of agent configurations
            raw_data: Data from data source (if any)
            user_input: User input for the run

        Returns:
            ExecutionContext with all results and logs
        """
        run_id = str(uuid.uuid4())[:8]
        context = ExecutionContext(
            run_id=run_id,
            workflow_id=workflow.id or 0,
            variables={
                "raw_data": raw_data,
                "user_input": user_input
            }
        )

        # Build node lookup
        node_lookup = {node.node_id: node for node in agent_nodes}

        # Get execution order
        order = self.get_execution_order(workflow)

        # Execute each node in order
        for node_id in order:
            node = node_lookup.get(node_id)
            if not node:
                continue

            # Skip non-agent nodes
            if node.node_type != "agent":
                continue

            # Get model config
            model_config = self.model_configs.get(node.model_name)
            if not model_config:
                # Log error and skip
                log = RunLog(
                    workflow_id=workflow.id,
                    run_id=run_id,
                    node_id=node_id,
                    node_name=node.name,
                    model_name=node.model_name,
                    status="error",
                    error_message=f"Model '{node.model_name}' not found in configuration"
                )
                context.logs.append(log)
                continue

            # Build variables for this node
            variables = dict(context.variables)

            # Add outputs from upstream nodes
            upstream = self.get_upstream_nodes(workflow, node_id)
            for upstream_id in upstream:
                if upstream_id in context.results:
                    variables[f"{upstream_id}_output"] = context.results[upstream_id].output

            # Create and run agent
            agent = Agent(
                node_id=node_id,
                name=node.name,
                model_config=model_config,
                system_message=node.system_message,
                human_message=node.human_message,
                temperature=node.temperature,
                max_tokens=node.max_tokens
            )

            result = agent.run(variables)
            context.results[node_id] = result

            # Create log entry
            log = RunLog(
                workflow_id=workflow.id,
                run_id=run_id,
                node_id=node_id,
                node_name=node.name,
                model_name=result.model_name,
                system_message=node.system_message,
                human_message=node.human_message,
                output=result.output,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                execution_time_ms=result.execution_time_ms,
                status=result.status,
                error_message=result.error_message
            )
            context.logs.append(log)

        return context

    def save_logs(self, context: ExecutionContext):
        """Save execution logs to database.

        Args:
            context: ExecutionContext with logs to save
        """
        with session_scope() as session:
            for log in context.logs:
                session.add(log)
