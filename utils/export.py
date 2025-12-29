"""Export Utilities

Provides functions for exporting workflows, prompts, and outputs.
"""

import json
import zipfile
import io
from datetime import datetime
from typing import Any

from database.models import Workflow, AgentNode, RunLog


def export_workflow(
    workflow: Workflow,
    agent_nodes: list[AgentNode]
) -> dict[str, Any]:
    """Export a workflow to a dictionary format.

    Args:
        workflow: Workflow to export
        agent_nodes: Associated agent nodes

    Returns:
        Dictionary containing workflow data
    """
    return {
        "name": workflow.name,
        "description": workflow.description,
        "nodes": workflow.nodes,
        "edges": workflow.edges,
        "agents": [
            {
                "node_id": node.node_id,
                "name": node.name,
                "node_type": node.node_type,
                "system_message": node.system_message,
                "human_message": node.human_message,
                "model_name": node.model_name,
                "temperature": node.temperature,
                "max_tokens": node.max_tokens
            }
            for node in agent_nodes
        ],
        "exported_at": datetime.utcnow().isoformat()
    }


def export_workflow_json(
    workflow: Workflow,
    agent_nodes: list[AgentNode]
) -> str:
    """Export a workflow to JSON string.

    Args:
        workflow: Workflow to export
        agent_nodes: Associated agent nodes

    Returns:
        JSON string
    """
    data = export_workflow(workflow, agent_nodes)
    return json.dumps(data, indent=2, default=str)


def export_session(
    workflow: Workflow,
    agent_nodes: list[AgentNode],
    run_logs: list[RunLog],
    data_config: dict[str, Any] | None = None
) -> bytes:
    """Export a complete session to a ZIP file.

    Args:
        workflow: Workflow configuration
        agent_nodes: Agent configurations
        run_logs: Execution logs
        data_config: Data source configuration

    Returns:
        ZIP file as bytes
    """
    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        # Workflow configuration
        workflow_data = export_workflow(workflow, agent_nodes)
        zf.writestr(
            "workflow.json",
            json.dumps(workflow_data, indent=2, default=str)
        )

        # Individual prompt files for easy editing
        for node in agent_nodes:
            if node.node_type == "agent":
                prompt_data = {
                    "node_id": node.node_id,
                    "name": node.name,
                    "model_name": node.model_name,
                    "temperature": node.temperature,
                    "max_tokens": node.max_tokens,
                    "system_message": node.system_message,
                    "human_message": node.human_message
                }
                zf.writestr(
                    f"prompts/{node.node_id}.json",
                    json.dumps(prompt_data, indent=2)
                )

                # Also save as plain text for easy reading
                prompt_text = f"""# {node.name}
Model: {node.model_name}
Temperature: {node.temperature}
Max Tokens: {node.max_tokens}

## System Message
{node.system_message}

## Human Message
{node.human_message}
"""
                zf.writestr(f"prompts/{node.node_id}.md", prompt_text)

        # Run logs grouped by run_id
        runs: dict[str, list[RunLog]] = {}
        for log in run_logs:
            if log.run_id not in runs:
                runs[log.run_id] = []
            runs[log.run_id].append(log)

        for run_id, logs in runs.items():
            run_data = {
                "run_id": run_id,
                "workflow_id": logs[0].workflow_id,
                "created_at": logs[0].created_at.isoformat(),
                "logs": [
                    {
                        "node_id": log.node_id,
                        "node_name": log.node_name,
                        "model_name": log.model_name,
                        "system_message": log.system_message,
                        "human_message": log.human_message,
                        "output": log.output,
                        "prompt_tokens": log.prompt_tokens,
                        "completion_tokens": log.completion_tokens,
                        "total_tokens": log.total_tokens,
                        "execution_time_ms": log.execution_time_ms,
                        "status": log.status,
                        "error_message": log.error_message
                    }
                    for log in logs
                ]
            }
            zf.writestr(
                f"runs/{run_id}.json",
                json.dumps(run_data, indent=2, default=str)
            )

        # Data configuration
        if data_config:
            # Don't include the full dataframe
            config_to_save = {k: v for k, v in data_config.items() if k != "dataframe"}
            zf.writestr(
                "data_config.json",
                json.dumps(config_to_save, indent=2, default=str)
            )

        # README
        readme = f"""# AI Ski Coach Playground Export

Exported: {datetime.utcnow().isoformat()}
Workflow: {workflow.name}

## Contents

- `workflow.json` - Complete workflow configuration
- `prompts/` - Individual agent prompts (JSON and Markdown)
- `runs/` - Execution logs for each run
- `data_config.json` - Data source configuration

## How to Import

1. Open the AI Ski Coach Playground
2. Go to File > Import Workflow
3. Select this ZIP file

"""
        zf.writestr("README.md", readme)

    buffer.seek(0)
    return buffer.getvalue()


def import_workflow(data: dict[str, Any]) -> tuple[Workflow, list[AgentNode]]:
    """Import a workflow from exported data.

    Args:
        data: Dictionary from export_workflow

    Returns:
        Tuple of (Workflow, list of AgentNodes)
    """
    workflow = Workflow(
        name=data.get("name", "Imported Workflow"),
        description=data.get("description", ""),
        nodes_json=json.dumps(data.get("nodes", [])),
        edges_json=json.dumps(data.get("edges", []))
    )

    agent_nodes = []
    for agent_data in data.get("agents", []):
        node = AgentNode(
            node_id=agent_data.get("node_id", ""),
            name=agent_data.get("name", ""),
            node_type=agent_data.get("node_type", "agent"),
            system_message=agent_data.get("system_message", ""),
            human_message=agent_data.get("human_message", ""),
            model_name=agent_data.get("model_name", ""),
            temperature=agent_data.get("temperature", 0.7),
            max_tokens=agent_data.get("max_tokens", 2000)
        )
        agent_nodes.append(node)

    return workflow, agent_nodes
