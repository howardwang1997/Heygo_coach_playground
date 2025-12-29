"""AI Ski Coach Multi-Agent Playground

Main Streamlit application for designing and testing multi-agent workflows.
Run with: streamlit run app.py
"""

import streamlit as st
import json
from datetime import datetime

# Initialize database
from database.connection import init_db, get_session, session_scope
from database.models import Workflow, AgentNode, RunLog
from sqlmodel import select

# Import components
from components.node_editor import render_node_editor, render_node_legend
from components.prompt_editor import render_prompt_editor, get_variable_options
from components.data_viewer import render_data_viewer, format_data_for_prompt
from components.run_panel import render_run_panel, render_execution_logs, render_run_history

# Import utilities
from utils.export import export_workflow_json, export_session, import_workflow
from config.models import load_model_configs

# Page configuration
st.set_page_config(
    page_title="AI Ski Coach Playground",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize database on first run
init_db()


def init_session_state():
    """Initialize session state variables."""
    if "current_workflow_id" not in st.session_state:
        st.session_state.current_workflow_id = None
    if "nodes" not in st.session_state:
        st.session_state.nodes = []
    if "edges" not in st.session_state:
        st.session_state.edges = []
    if "agent_configs" not in st.session_state:
        st.session_state.agent_configs = {}
    if "selected_node_id" not in st.session_state:
        st.session_state.selected_node_id = None
    if "last_run_context" not in st.session_state:
        st.session_state.last_run_context = None
    if "data_config" not in st.session_state:
        st.session_state.data_config = None


def load_workflow(workflow_id: int):
    """Load a workflow and its agents from the database."""
    session = get_session()

    workflow = session.get(Workflow, workflow_id)
    if workflow:
        st.session_state.current_workflow_id = workflow_id
        st.session_state.nodes = workflow.nodes
        st.session_state.edges = workflow.edges

        # Load agent configs
        agents = session.exec(
            select(AgentNode).where(AgentNode.workflow_id == workflow_id)
        ).all()

        st.session_state.agent_configs = {
            agent.node_id: {
                "name": agent.name,
                "type": agent.node_type,
                "system_message": agent.system_message,
                "human_message": agent.human_message,
                "model_name": agent.model_name,
                "temperature": agent.temperature,
                "max_tokens": agent.max_tokens
            }
            for agent in agents
        }

    session.close()


def save_workflow(name: str, description: str = ""):
    """Save the current workflow to the database."""
    with session_scope() as session:
        if st.session_state.current_workflow_id:
            # Update existing
            workflow = session.get(Workflow, st.session_state.current_workflow_id)
            if workflow:
                workflow.name = name
                workflow.description = description
                workflow.nodes = st.session_state.nodes
                workflow.edges = st.session_state.edges
                workflow.updated_at = datetime.utcnow()
        else:
            # Create new
            workflow = Workflow(
                name=name,
                description=description,
                nodes_json=json.dumps(st.session_state.nodes),
                edges_json=json.dumps(st.session_state.edges)
            )
            session.add(workflow)
            session.flush()
            st.session_state.current_workflow_id = workflow.id

        # Save agent configs
        workflow_id = st.session_state.current_workflow_id

        # Delete existing agents for this workflow
        existing = session.exec(
            select(AgentNode).where(AgentNode.workflow_id == workflow_id)
        ).all()
        for agent in existing:
            session.delete(agent)

        # Create new agents
        for node in st.session_state.nodes:
            node_id = node["id"]
            config = st.session_state.agent_configs.get(node_id, {})

            agent = AgentNode(
                workflow_id=workflow_id,
                node_id=node_id,
                name=config.get("name", node.get("name", node_id)),
                node_type=node.get("type", "agent"),
                system_message=config.get("system_message", ""),
                human_message=config.get("human_message", ""),
                model_name=config.get("model_name", ""),
                temperature=config.get("temperature", 0.7),
                max_tokens=config.get("max_tokens", 2000),
                position_x=node.get("position_x", 0),
                position_y=node.get("position_y", 0)
            )
            session.add(agent)


def render_sidebar():
    """Render the sidebar with workflow management."""
    with st.sidebar:
        st.title("Workflows")

        # List existing workflows
        session = get_session()
        workflows = session.exec(select(Workflow).order_by(Workflow.updated_at.desc())).all()
        session.close()

        # New workflow button
        if st.button("+ New Workflow", use_container_width=True):
            st.session_state.current_workflow_id = None
            st.session_state.nodes = []
            st.session_state.edges = []
            st.session_state.agent_configs = {}
            st.session_state.selected_node_id = None
            st.rerun()

        st.markdown("---")

        # Workflow list
        for wf in workflows:
            col1, col2 = st.columns([3, 1])
            with col1:
                is_current = wf.id == st.session_state.current_workflow_id
                label = f"{'> ' if is_current else ''}{wf.name}"
                if st.button(label, key=f"wf_{wf.id}", use_container_width=True):
                    load_workflow(wf.id)
                    st.rerun()
            with col2:
                if st.button("X", key=f"del_{wf.id}"):
                    with session_scope() as session:
                        workflow = session.get(Workflow, wf.id)
                        if workflow:
                            session.delete(workflow)
                    if st.session_state.current_workflow_id == wf.id:
                        st.session_state.current_workflow_id = None
                    st.rerun()

        st.markdown("---")

        # Model configuration status
        st.subheader("Models")
        models = load_model_configs()
        if models:
            for name in models:
                st.markdown(f"- {name}")
        else:
            st.warning("No models configured. Edit .env file.")

        st.markdown("---")

        # Import/Export
        st.subheader("Import/Export")

        # Export button
        if st.session_state.current_workflow_id:
            if st.button("Export Workflow", use_container_width=True):
                session = get_session()
                workflow = session.get(Workflow, st.session_state.current_workflow_id)
                agents = session.exec(
                    select(AgentNode).where(AgentNode.workflow_id == st.session_state.current_workflow_id)
                ).all()
                logs = session.exec(
                    select(RunLog).where(RunLog.workflow_id == st.session_state.current_workflow_id)
                ).all()
                session.close()

                if workflow:
                    zip_data = export_session(workflow, list(agents), list(logs), st.session_state.data_config)
                    st.download_button(
                        "Download ZIP",
                        data=zip_data,
                        file_name=f"{workflow.name.replace(' ', '_')}_export.zip",
                        mime="application/zip"
                    )

        # Import
        uploaded = st.file_uploader("Import Workflow", type=["json"])
        if uploaded:
            try:
                data = json.load(uploaded)
                workflow, agents = import_workflow(data)

                # Save to database
                with session_scope() as session:
                    session.add(workflow)
                    session.flush()
                    for agent in agents:
                        agent.workflow_id = workflow.id
                        session.add(agent)

                st.success(f"Imported: {workflow.name}")
                st.rerun()
            except Exception as e:
                st.error(f"Import failed: {e}")


def render_main_content():
    """Render the main content area."""
    # Header
    col1, col2, col3, col4 = st.columns([4, 1, 1, 1])

    with col1:
        workflow_name = st.text_input(
            "Workflow Name",
            value="New Workflow" if not st.session_state.current_workflow_id else "",
            placeholder="Enter workflow name...",
            label_visibility="collapsed"
        )

    with col2:
        if st.button("Save", type="primary", use_container_width=True):
            if workflow_name:
                save_workflow(workflow_name)
                st.success("Saved!")
            else:
                st.warning("Enter a name first")

    with col3:
        if st.button("Run", type="secondary", use_container_width=True):
            st.session_state.active_tab = "Run"

    with col4:
        if st.button("Clear", use_container_width=True):
            st.session_state.nodes = []
            st.session_state.edges = []
            st.session_state.agent_configs = {}
            st.session_state.selected_node_id = None
            st.rerun()

    # Tabs for different views
    tab1, tab2, tab3, tab4 = st.tabs(["Workflow Editor", "Data Source", "Run", "History"])

    with tab1:
        render_workflow_tab()

    with tab2:
        render_data_tab()

    with tab3:
        render_run_tab()

    with tab4:
        render_history_tab()


def render_workflow_tab():
    """Render the workflow editor tab."""
    # Node editor
    st.markdown("### Workflow Design")
    render_node_legend()

    nodes, edges, selected = render_node_editor(
        nodes=st.session_state.nodes if st.session_state.nodes else None,
        edges=st.session_state.edges if st.session_state.edges else None
    )

    # Update state
    st.session_state.nodes = nodes
    st.session_state.edges = edges

    if selected:
        st.session_state.selected_node_id = selected

    st.markdown("---")

    # Prompt editor for selected node
    if st.session_state.selected_node_id:
        selected_node = None
        for node in st.session_state.nodes:
            if node["id"] == st.session_state.selected_node_id:
                selected_node = node
                break

        if selected_node:
            config = st.session_state.agent_configs.get(selected_node["id"], {})

            available_vars = get_variable_options(
                selected_node["id"],
                st.session_state.nodes,
                st.session_state.edges
            )

            updated = render_prompt_editor(
                node_id=selected_node["id"],
                node_name=config.get("name", selected_node.get("name", selected_node["id"])),
                node_type=selected_node.get("type", "agent"),
                system_message=config.get("system_message", ""),
                human_message=config.get("human_message", ""),
                model_name=config.get("model_name", ""),
                temperature=config.get("temperature", 0.7),
                max_tokens=config.get("max_tokens", 2000),
                available_variables=available_vars
            )

            # Update config
            st.session_state.agent_configs[selected_node["id"]] = updated

            # Update node name in nodes list
            for i, node in enumerate(st.session_state.nodes):
                if node["id"] == selected_node["id"]:
                    st.session_state.nodes[i]["name"] = updated.get("name", node.get("name"))
                    break
    else:
        st.info("Click on a node in the editor above to configure its prompt.")


def render_data_tab():
    """Render the data source tab."""
    st.markdown("### Data Source Configuration")
    st.session_state.data_config = render_data_viewer()


def render_run_tab():
    """Render the run tab."""
    # Build workflow and agent nodes from current state
    if not st.session_state.nodes:
        st.warning("Create a workflow first.")
        return

    # Create temporary workflow object
    workflow = Workflow(
        id=st.session_state.current_workflow_id or 0,
        name="Current Workflow",
        nodes_json=json.dumps(st.session_state.nodes),
        edges_json=json.dumps(st.session_state.edges)
    )

    # Create agent nodes
    agent_nodes = []
    for node in st.session_state.nodes:
        config = st.session_state.agent_configs.get(node["id"], {})
        agent_nodes.append(AgentNode(
            workflow_id=workflow.id,
            node_id=node["id"],
            name=config.get("name", node.get("name", node["id"])),
            node_type=node.get("type", "agent"),
            system_message=config.get("system_message", ""),
            human_message=config.get("human_message", ""),
            model_name=config.get("model_name", ""),
            temperature=config.get("temperature", 0.7),
            max_tokens=config.get("max_tokens", 2000)
        ))

    # Get formatted data
    raw_data = ""
    if st.session_state.data_config:
        raw_data = format_data_for_prompt(st.session_state.data_config)

    # Run panel
    context = render_run_panel(workflow, agent_nodes, raw_data)

    if context:
        st.session_state.last_run_context = context

    # Show logs
    render_execution_logs(st.session_state.last_run_context)


def render_history_tab():
    """Render the run history tab."""
    if st.session_state.current_workflow_id:
        render_run_history(st.session_state.current_workflow_id)
    else:
        st.info("Save your workflow to view run history.")


def main():
    """Main application entry point."""
    init_session_state()
    render_sidebar()
    render_main_content()


if __name__ == "__main__":
    main()
