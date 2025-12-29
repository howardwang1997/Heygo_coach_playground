"""Prompt Editor Component

Provides an interface for editing agent prompts with variable insertion.
"""

import streamlit as st
from typing import Any

from config.models import load_model_configs


def get_variable_options(
    node_id: str,
    all_nodes: list[dict],
    edges: list[dict]
) -> list[str]:
    """Get available variables for a node based on workflow structure.

    Args:
        node_id: Current node ID
        all_nodes: All nodes in the workflow
        edges: All edges in the workflow

    Returns:
        List of available variable names
    """
    variables = ["user_input", "raw_data"]

    # Find upstream nodes (nodes that feed into this one)
    upstream_ids = [e["source"] for e in edges if e.get("target") == node_id]

    for upstream_id in upstream_ids:
        # Find the node
        for node in all_nodes:
            if node["id"] == upstream_id:
                node_type = node.get("type", "agent")
                if node_type == "agent":
                    variables.append(f"{upstream_id}_output")
                break

    return variables


def render_prompt_editor(
    node_id: str,
    node_name: str,
    node_type: str,
    system_message: str = "",
    human_message: str = "",
    model_name: str = "",
    temperature: float = 0.7,
    max_tokens: int = 2000,
    available_variables: list[str] | None = None,
    key: str = "prompt_editor"
) -> dict[str, Any]:
    """Render the prompt editor for a selected node.

    Args:
        node_id: ID of the selected node
        node_name: Display name of the node
        node_type: Type of node (data_source, agent, output)
        system_message: Current system message
        human_message: Current human message
        model_name: Current model name
        temperature: Current temperature setting
        max_tokens: Current max tokens setting
        available_variables: List of available variable names
        key: Unique key for the component

    Returns:
        Dictionary with updated values
    """
    available_variables = available_variables or ["user_input", "raw_data"]

    st.subheader(f"Edit: {node_name}")

    # Node name edit
    new_name = st.text_input(
        "Node Name",
        value=node_name,
        key=f"{key}_name"
    )

    # Different UI for different node types
    if node_type == "data_source":
        st.info("Data source nodes load data from the database. "
                "Configure data loading in the Data tab.")
        return {
            "node_id": node_id,
            "name": new_name,
            "type": node_type
        }

    if node_type == "output":
        st.info("Output nodes display the final result of the workflow.")
        return {
            "node_id": node_id,
            "name": new_name,
            "type": node_type
        }

    # Agent node - full prompt editor
    st.markdown("---")

    # Model selection
    model_configs = load_model_configs()
    model_names = list(model_configs.keys())

    if not model_names:
        st.warning("No models configured. Add models to your .env file.")
        model_names = ["(no models configured)"]

    current_model_idx = 0
    if model_name in model_names:
        current_model_idx = model_names.index(model_name)

    selected_model = st.selectbox(
        "Model",
        options=model_names,
        index=current_model_idx,
        key=f"{key}_model"
    )

    # Temperature and max tokens
    col1, col2 = st.columns(2)
    with col1:
        new_temperature = st.slider(
            "Temperature",
            min_value=0.0,
            max_value=2.0,
            value=temperature,
            step=0.1,
            key=f"{key}_temp"
        )
    with col2:
        new_max_tokens = st.number_input(
            "Max Tokens",
            min_value=100,
            max_value=8000,
            value=max_tokens,
            step=100,
            key=f"{key}_tokens"
        )

    st.markdown("---")

    # Variable insertion helper
    st.markdown("**Available Variables** (click to copy):")
    var_cols = st.columns(min(len(available_variables), 4))
    for i, var in enumerate(available_variables):
        with var_cols[i % 4]:
            st.code(f"{{{{{var}}}}}")

    # System message
    new_system = st.text_area(
        "System Message",
        value=system_message,
        height=150,
        placeholder="Enter the system prompt for this agent...\n\n"
                    "Example: You are an expert ski coach analyzing motion data...",
        key=f"{key}_system"
    )

    # Human message
    new_human = st.text_area(
        "Human Message",
        value=human_message,
        height=200,
        placeholder="Enter the user prompt...\n\n"
                    "Use {{raw_data}} to include data from the data source.\n"
                    "Use {{agent_1_output}} to include output from agent_1.\n"
                    "Use {{user_input}} to include runtime user input.",
        key=f"{key}_human"
    )

    # Preview section
    with st.expander("Preview Substituted Prompt"):
        preview_vars = {
            "raw_data": "[Sample IMU data would appear here]",
            "user_input": "[User input would appear here]"
        }
        for var in available_variables:
            if var.endswith("_output"):
                preview_vars[var] = f"[Output from {var.replace('_output', '')} would appear here]"

        import re
        def substitute(template):
            def replace_var(match):
                var_name = match.group(1).strip()
                return preview_vars.get(var_name, match.group(0))
            return re.sub(r"\{\{([^}]+)\}\}", replace_var, template)

        if new_system:
            st.markdown("**System:**")
            st.text(substitute(new_system))
        if new_human:
            st.markdown("**Human:**")
            st.text(substitute(new_human))

    return {
        "node_id": node_id,
        "name": new_name,
        "type": node_type,
        "model_name": selected_model,
        "system_message": new_system,
        "human_message": new_human,
        "temperature": new_temperature,
        "max_tokens": int(new_max_tokens)
    }


def render_quick_prompt_templates() -> str | None:
    """Render quick-start prompt templates.

    Returns:
        Selected template content or None
    """
    templates = {
        "Ski Technique Analyzer": {
            "system": "You are an expert ski coach specializing in analyzing skiing technique from sensor data. "
                      "Analyze the provided IMU data and identify technique issues, balance problems, and areas for improvement.",
            "human": "Analyze the following skiing session data and provide coaching feedback:\n\n{{raw_data}}\n\n"
                     "Focus on: body position, edge control, and timing of movements."
        },
        "Performance Summarizer": {
            "system": "You are a sports performance analyst. Summarize the key metrics and insights "
                      "from the technical analysis provided.",
            "human": "Based on the following technical analysis:\n\n{{agent_1_output}}\n\n"
                     "Provide a concise summary with 3 key takeaways and 2 specific drills to improve."
        },
        "Custom (Empty)": {
            "system": "",
            "human": ""
        }
    }

    selected = st.selectbox(
        "Load Template",
        options=list(templates.keys()),
        key="template_selector"
    )

    if st.button("Apply Template"):
        return templates[selected]

    return None
