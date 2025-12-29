"""Run Panel Component

Provides the execution interface and logging display for workflows.
"""

import streamlit as st
from datetime import datetime
from typing import Any

from database.models import Workflow, AgentNode, RunLog
from agents.executor import WorkflowExecutor, ExecutionContext


def render_run_panel(
    workflow: Workflow | None,
    agent_nodes: list[AgentNode],
    raw_data: str = "",
    key: str = "run_panel"
) -> ExecutionContext | None:
    """Render the workflow execution panel.

    Args:
        workflow: Current workflow configuration
        agent_nodes: List of agent node configurations
        raw_data: Formatted raw data string
        key: Unique key for the component

    Returns:
        ExecutionContext if run was executed, None otherwise
    """
    st.subheader("Run Workflow")

    if not workflow:
        st.warning("No workflow configured. Create a workflow first.")
        return None

    if not agent_nodes:
        st.warning("No agents configured. Add agents to your workflow.")
        return None

    # User input for runtime
    user_input = st.text_area(
        "User Input (optional)",
        placeholder="Enter any additional input for this run...\n"
                    "This will be available as {{user_input}} in prompts.",
        height=100,
        key=f"{key}_user_input"
    )

    # Run button
    col1, col2 = st.columns([1, 3])
    with col1:
        run_clicked = st.button(
            "Run Workflow",
            type="primary",
            key=f"{key}_run"
        )

    context = None

    if run_clicked:
        with st.spinner("Executing workflow..."):
            try:
                executor = WorkflowExecutor()
                context = executor.execute(
                    workflow=workflow,
                    agent_nodes=agent_nodes,
                    raw_data=raw_data,
                    user_input=user_input
                )

                # Save logs to database
                executor.save_logs(context)

                st.success(f"Workflow completed! Run ID: {context.run_id}")

            except Exception as e:
                st.error(f"Execution failed: {str(e)}")
                return None

    return context


def render_execution_logs(
    context: ExecutionContext | None,
    key: str = "logs"
):
    """Render the execution logs from a workflow run.

    Args:
        context: ExecutionContext from workflow execution
        key: Unique key for the component
    """
    st.subheader("Execution Logs")

    if not context:
        st.info("Run a workflow to see execution logs.")
        return

    st.markdown(f"**Run ID:** `{context.run_id}`")

    for i, log in enumerate(context.logs):
        status_icon = "" if log.status == "success" else ""
        with st.expander(f"{status_icon} {log.node_name} ({log.model_name})", expanded=(i == len(context.logs) - 1)):
            # Metrics row
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Tokens", log.total_tokens)
            with col2:
                st.metric("Time", f"{log.execution_time_ms:.0f}ms")
            with col3:
                st.metric("Status", log.status.upper())

            # Show prompts
            if log.system_message:
                st.markdown("**System Message:**")
                st.text(log.system_message[:500] + "..." if len(log.system_message) > 500 else log.system_message)

            st.markdown("**Human Message:**")
            st.text(log.human_message[:500] + "..." if len(log.human_message) > 500 else log.human_message)

            # Show output or error
            if log.status == "success":
                st.markdown("**Output:**")
                st.markdown(log.output)
            else:
                st.error(f"Error: {log.error_message}")


def render_run_history(
    workflow_id: int,
    key: str = "history"
) -> list[RunLog]:
    """Render historical run logs for a workflow.

    Args:
        workflow_id: ID of the workflow
        key: Unique key for the component

    Returns:
        List of selected RunLog entries
    """
    from database.connection import get_session
    from sqlmodel import select

    st.subheader("Run History")

    session = get_session()
    logs = session.exec(
        select(RunLog)
        .where(RunLog.workflow_id == workflow_id)
        .order_by(RunLog.created_at.desc())
        .limit(50)
    ).all()
    session.close()

    if not logs:
        st.info("No run history available.")
        return []

    # Group by run_id
    runs: dict[str, list[RunLog]] = {}
    for log in logs:
        if log.run_id not in runs:
            runs[log.run_id] = []
        runs[log.run_id].append(log)

    # Display runs
    for run_id, run_logs in list(runs.items())[:10]:
        first_log = run_logs[0]
        total_tokens = sum(log.total_tokens for log in run_logs)
        total_time = sum(log.execution_time_ms for log in run_logs)
        status = "error" if any(log.status == "error" for log in run_logs) else "success"

        status_icon = "" if status == "success" else ""

        with st.expander(
            f"{status_icon} Run {run_id} - {first_log.created_at.strftime('%Y-%m-%d %H:%M')} "
            f"({total_tokens} tokens, {total_time:.0f}ms)"
        ):
            for log in run_logs:
                st.markdown(f"**{log.node_name}** ({log.model_name})")
                if log.status == "success":
                    st.text(log.output[:300] + "..." if len(log.output) > 300 else log.output)
                else:
                    st.error(log.error_message)
                st.markdown("---")

    return logs


def render_comparison_view(
    logs1: list[RunLog],
    logs2: list[RunLog],
    key: str = "compare"
):
    """Render a side-by-side comparison of two runs.

    Args:
        logs1: Logs from first run
        logs2: Logs from second run
        key: Unique key for the component
    """
    st.subheader("Compare Runs")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown(f"**Run 1** ({logs1[0].run_id if logs1 else 'N/A'})")
        for log in logs1:
            st.markdown(f"*{log.node_name}* ({log.model_name})")
            st.text(log.output[:200] + "..." if len(log.output) > 200 else log.output)

    with col2:
        st.markdown(f"**Run 2** ({logs2[0].run_id if logs2 else 'N/A'})")
        for log in logs2:
            st.markdown(f"*{log.node_name}* ({log.model_name})")
            st.text(log.output[:200] + "..." if len(log.output) > 200 else log.output)
