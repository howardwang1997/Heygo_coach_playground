"""Visual Node Editor Component

Provides a drag-and-drop interface for designing multi-agent workflows.
Uses streamlit-flow-component for the visual graph editor.
"""

import streamlit as st
from streamlit_flow import streamlit_flow
from streamlit_flow.elements import StreamlitFlowNode, StreamlitFlowEdge
from streamlit_flow.state import StreamlitFlowState
from streamlit_flow.layouts import TreeLayout

from typing import Callable
import uuid


# Node type configurations
NODE_TYPES = {
    "data_source": {
        "label": "Data Source",
        "color": "#4CAF50",  # Green
        "description": "Raw data input"
    },
    "agent": {
        "label": "Agent",
        "color": "#2196F3",  # Blue
        "description": "LLM-powered agent"
    },
    "output": {
        "label": "Output",
        "color": "#FF9800",  # Orange
        "description": "Final output"
    }
}


def create_default_nodes() -> list[StreamlitFlowNode]:
    """Create default starter nodes for a new workflow."""
    return [
        StreamlitFlowNode(
            id="data_source_1",
            pos=(100, 100),
            data={"label": "IMU Data", "node_type_key": "data_source"},
            node_type="input",
            source_position="right",
            target_position="left",
            deletable=True,
            style={"background": NODE_TYPES["data_source"]["color"], "color": "white"}
        ),
        StreamlitFlowNode(
            id="agent_1",
            pos=(350, 100),
            data={"label": "Ski Coach Agent", "node_type_key": "agent"},
            node_type="default",
            source_position="right",
            target_position="left",
            deletable=True,
            style={"background": NODE_TYPES["agent"]["color"], "color": "white"}
        ),
        StreamlitFlowNode(
            id="output_1",
            pos=(600, 100),
            data={"label": "Coaching Output", "node_type_key": "output"},
            node_type="output",
            source_position="right",
            target_position="left",
            deletable=True,
            style={"background": NODE_TYPES["output"]["color"], "color": "white"}
        )
    ]


def create_default_edges() -> list[StreamlitFlowEdge]:
    """Create default starter edges for a new workflow."""
    return [
        StreamlitFlowEdge(
            id="edge_1",
            source="data_source_1",
            target="agent_1",
            animated=True
        ),
        StreamlitFlowEdge(
            id="edge_2",
            source="agent_1",
            target="output_1",
            animated=True
        )
    ]


def nodes_to_flow_format(nodes: list[dict]) -> list[StreamlitFlowNode]:
    """Convert internal node format to streamlit-flow format."""
    flow_nodes = []
    for node in nodes:
        node_type_key = node.get("type", "agent")
        style = {"background": NODE_TYPES.get(node_type_key, NODE_TYPES["agent"])["color"], "color": "white"}

        # Determine flow node type
        if node_type_key == "data_source":
            flow_type = "input"
        elif node_type_key == "output":
            flow_type = "output"
        else:
            flow_type = "default"

        flow_nodes.append(StreamlitFlowNode(
            id=node["id"],
            pos=(node.get("position_x", 0), node.get("position_y", 0)),
            data={"label": node.get("name", node["id"]), "node_type_key": node_type_key},
            node_type=flow_type,
            source_position="right",
            target_position="left",
            deletable=True,
            style=style
        ))
    return flow_nodes


def edges_to_flow_format(edges: list[dict]) -> list[StreamlitFlowEdge]:
    """Convert internal edge format to streamlit-flow format."""
    return [
        StreamlitFlowEdge(
            id=edge.get("id", f"{edge['source']}-{edge['target']}"),
            source=edge["source"],
            target=edge["target"],
            animated=True
        )
        for edge in edges
    ]


def flow_to_internal_format(state: StreamlitFlowState) -> tuple[list[dict], list[dict]]:
    """Convert streamlit-flow state to internal format."""
    nodes = []
    for node in state.nodes:
        # StreamlitFlowNode stores node_type as 'type' attribute
        flow_type = getattr(node, 'type', 'default')

        # Check if we have stored the actual node type key in data
        data = node.data if isinstance(node.data, dict) else {}
        node_type = data.get("node_type_key")

        if not node_type:
            # Fallback to flow_type mapping
            node_type = "agent"
            if flow_type == "input":
                node_type = "data_source"
            elif flow_type == "output":
                node_type = "output"

        # Position can be stored as 'position' or 'pos', and may be tuple, list, or dict
        pos = getattr(node, 'position', None) or getattr(node, 'pos', None)
        pos_x, pos_y = 0, 0
        if pos:
            if isinstance(pos, dict):
                pos_x = pos.get('x', 0)
                pos_y = pos.get('y', 0)
            elif isinstance(pos, (list, tuple)) and len(pos) >= 2:
                pos_x = pos[0]
                pos_y = pos[1]

        nodes.append({
            "id": node.id,
            "name": data.get("label", node.id) if data else node.id,
            "type": node_type,
            "position_x": pos_x,
            "position_y": pos_y
        })

    edges = []
    for edge in state.edges:
        edges.append({
            "id": edge.id,
            "source": edge.source,
            "target": edge.target
        })

    return nodes, edges


def render_node_editor(
    nodes: list[dict] | None = None,
    edges: list[dict] | None = None,
    on_node_select: Callable[[str], None] | None = None,
    key: str = "workflow_editor"
) -> tuple[list[dict], list[dict], str | None]:
    """Render the visual node editor.

    Args:
        nodes: List of node dictionaries
        edges: List of edge dictionaries
        on_node_select: Callback when a node is selected
        key: Unique key for the component

    Returns:
        Tuple of (updated_nodes, updated_edges, selected_node_id)
    """
    # Initialize node counter in session state for unique IDs
    if f"{key}_node_counter" not in st.session_state:
        st.session_state[f"{key}_node_counter"] = 10

    # Convert to flow format or use defaults
    if nodes:
        flow_nodes = nodes_to_flow_format(nodes)
    else:
        flow_nodes = create_default_nodes()

    if edges:
        flow_edges = edges_to_flow_format(edges)
    else:
        flow_edges = create_default_edges()

    # Toolbar for adding nodes
    col1, col2, col3, col4 = st.columns([1, 1, 1, 1])

    with col1:
        if st.button("+ Data Source", key=f"{key}_add_data", use_container_width=True):
            st.session_state[f"{key}_node_counter"] += 1
            new_id = f"data_source_{st.session_state[f'{key}_node_counter']}"
            flow_nodes.append(StreamlitFlowNode(
                id=new_id,
                pos=(100, len(flow_nodes) * 120),
                data={"label": "New Data Source", "node_type_key": "data_source"},
                node_type="input",
                source_position="right",
                target_position="left",
                deletable=True,
                style={"background": NODE_TYPES["data_source"]["color"], "color": "white"}
            ))
            st.rerun()

    with col2:
        if st.button("+ Agent", key=f"{key}_add_agent", use_container_width=True):
            st.session_state[f"{key}_node_counter"] += 1
            new_id = f"agent_{st.session_state[f'{key}_node_counter']}"
            flow_nodes.append(StreamlitFlowNode(
                id=new_id,
                pos=(350, len(flow_nodes) * 120),
                data={"label": "New Agent", "node_type_key": "agent"},
                node_type="default",
                source_position="right",
                target_position="left",
                deletable=True,
                style={"background": NODE_TYPES["agent"]["color"], "color": "white"}
            ))
            st.rerun()

    with col3:
        if st.button("+ Output", key=f"{key}_add_output", use_container_width=True):
            st.session_state[f"{key}_node_counter"] += 1
            new_id = f"output_{st.session_state[f'{key}_node_counter']}"
            flow_nodes.append(StreamlitFlowNode(
                id=new_id,
                pos=(600, len(flow_nodes) * 120),
                data={"label": "New Output", "node_type_key": "output"},
                node_type="output",
                source_position="right",
                target_position="left",
                deletable=True,
                style={"background": NODE_TYPES["output"]["color"], "color": "white"}
            ))
            st.rerun()

    with col4:
        # Get current selected node from session state
        current_selected = st.session_state.get("selected_node_id")
        delete_disabled = not current_selected
        if st.button("Delete Selected", key=f"{key}_delete", use_container_width=True, disabled=delete_disabled):
            if current_selected:
                # Remove the node
                flow_nodes = [n for n in flow_nodes if n.id != current_selected]
                # Remove edges connected to this node
                flow_edges = [e for e in flow_edges if e.source != current_selected and e.target != current_selected]
                # Clear selection
                st.session_state.selected_node_id = None
                st.rerun()

    # Create initial state
    initial_state = StreamlitFlowState(nodes=flow_nodes, edges=flow_edges)

    # Render the flow editor
    state = streamlit_flow(
        key=key,
        state=initial_state,
        fit_view=True,
        height=400,
        enable_node_menu=True,
        enable_edge_menu=True,
        enable_pane_menu=True,
        hide_watermark=True
    )

    # Convert back to internal format
    updated_nodes, updated_edges = flow_to_internal_format(state)

    # Get selected node
    selected_node_id = None
    if state.selected_id and not state.selected_id.startswith("edge"):
        selected_node_id = state.selected_id
        if on_node_select:
            on_node_select(selected_node_id)

    return updated_nodes, updated_edges, selected_node_id


def render_node_legend():
    """Render a legend explaining node types."""
    st.markdown("**Node Types:**")
    cols = st.columns(len(NODE_TYPES))

    for i, (key, config) in enumerate(NODE_TYPES.items()):
        with cols[i]:
            st.markdown(
                f'<span style="background-color: {config["color"]}; '
                f'color: white; padding: 2px 8px; border-radius: 4px;">'
                f'{config["label"]}</span> - {config["description"]}',
                unsafe_allow_html=True
            )
