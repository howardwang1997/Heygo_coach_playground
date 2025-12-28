"""Base Agent Class

Provides the foundation for LLM-powered agents with prompt templating.
"""

import re
import time
from dataclasses import dataclass, field
from typing import Any

from config.models import ModelConfig, call_llm


@dataclass
class AgentResult:
    """Result from an agent execution."""
    output: str
    model_name: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    execution_time_ms: float = 0.0
    status: str = "success"
    error_message: str = ""


@dataclass
class Agent:
    """Base agent class for LLM-powered processing.

    Agents process inputs using configurable prompts and LLM models.
    Prompts support variable substitution with {{variable_name}} syntax.
    """

    node_id: str
    name: str
    model_config: ModelConfig
    system_message: str = ""
    human_message: str = ""
    temperature: float = 0.7
    max_tokens: int = 2000

    def substitute_variables(self, template: str, variables: dict[str, Any]) -> str:
        """Substitute {{variable}} placeholders in a template.

        Args:
            template: String with {{variable}} placeholders
            variables: Dictionary of variable names to values

        Returns:
            Template with variables substituted
        """
        def replace_var(match):
            var_name = match.group(1).strip()
            if var_name in variables:
                value = variables[var_name]
                # Convert non-string values to string
                if isinstance(value, (list, dict)):
                    import json
                    return json.dumps(value, indent=2, default=str)
                return str(value)
            return match.group(0)  # Keep original if not found

        pattern = r"\{\{([^}]+)\}\}"
        return re.sub(pattern, replace_var, template)

    def run(self, variables: dict[str, Any] | None = None) -> AgentResult:
        """Execute the agent with the given variables.

        Args:
            variables: Dictionary of variables to substitute in prompts
                - raw_data: Data loaded from database
                - agent_X_output: Output from previous agent X
                - user_input: Runtime user input

        Returns:
            AgentResult with output and metrics
        """
        variables = variables or {}

        # Substitute variables in prompts
        system_msg = self.substitute_variables(self.system_message, variables)
        human_msg = self.substitute_variables(self.human_message, variables)

        start_time = time.time()

        try:
            output, usage = call_llm(
                config=self.model_config,
                system_message=system_msg,
                human_message=human_msg,
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )

            execution_time = (time.time() - start_time) * 1000

            return AgentResult(
                output=output,
                model_name=self.model_config.name,
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                total_tokens=usage.get("total_tokens", 0),
                execution_time_ms=execution_time,
                status="success"
            )

        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            return AgentResult(
                output="",
                model_name=self.model_config.name,
                execution_time_ms=execution_time,
                status="error",
                error_message=str(e)
            )

    @staticmethod
    def get_available_variables(
        previous_agents: list[str],
        has_data_source: bool = True
    ) -> list[str]:
        """Get list of available variables for prompt templates.

        Args:
            previous_agents: List of agent node IDs that come before this one
            has_data_source: Whether workflow has a data source node

        Returns:
            List of available variable names
        """
        variables = ["user_input"]

        if has_data_source:
            variables.append("raw_data")

        for agent_id in previous_agents:
            variables.append(f"{agent_id}_output")

        return variables
