"""Data Viewer Component

Provides an interface for browsing and selecting raw IMU data.
"""

import streamlit as st
import pandas as pd
from datetime import datetime
from typing import Any

from database.connection import get_session, load_imu_data, seed_mock_data
from database.models import IMUData


def imu_data_to_dataframe(data: list[IMUData]) -> pd.DataFrame:
    """Convert IMU data records to a pandas DataFrame.

    Args:
        data: List of IMUData records

    Returns:
        DataFrame with IMU data
    """
    if not data:
        return pd.DataFrame()

    records = []
    for item in data:
        records.append({
            "timestamp": item.timestamp,
            "session_id": item.session_id,
            "accel_x": item.accel_x,
            "accel_y": item.accel_y,
            "accel_z": item.accel_z,
            "gyro_x": item.gyro_x,
            "gyro_y": item.gyro_y,
            "gyro_z": item.gyro_z,
            "label": item.label,
            "notes": item.notes
        })

    return pd.DataFrame(records)


def render_data_viewer(key: str = "data_viewer") -> dict[str, Any]:
    """Render the data viewer/selector component.

    Args:
        key: Unique key for the component

    Returns:
        Dictionary with selected data configuration
    """
    st.subheader("Data Source Configuration")

    # Ensure mock data exists
    seed_mock_data()

    # Get available sessions
    session = get_session()
    all_data = load_imu_data(session)
    session.close()

    if not all_data:
        st.warning("No IMU data available. Mock data will be generated.")
        seed_mock_data()
        session = get_session()
        all_data = load_imu_data(session)
        session.close()

    df = imu_data_to_dataframe(all_data)

    if df.empty:
        st.error("Failed to load data.")
        return {"data": None, "filters": {}}

    # Session selector
    sessions = df["session_id"].unique().tolist()
    selected_session = st.selectbox(
        "Session",
        options=sessions,
        key=f"{key}_session"
    )

    # Filter by session
    session_df = df[df["session_id"] == selected_session]

    # Label filter
    available_labels = session_df["label"].unique().tolist()
    selected_labels = st.multiselect(
        "Labels (optional filter)",
        options=available_labels,
        default=available_labels,
        key=f"{key}_labels"
    )

    # Apply label filter
    if selected_labels:
        filtered_df = session_df[session_df["label"].isin(selected_labels)]
    else:
        filtered_df = session_df

    # Sample size
    sample_size = st.slider(
        "Sample Size (rows to include)",
        min_value=10,
        max_value=len(filtered_df),
        value=min(50, len(filtered_df)),
        key=f"{key}_sample"
    )

    # Sample the data
    if len(filtered_df) > sample_size:
        display_df = filtered_df.head(sample_size)
    else:
        display_df = filtered_df

    # Display data preview
    st.markdown(f"**Preview** ({len(display_df)} of {len(filtered_df)} rows):")
    st.dataframe(display_df, use_container_width=True, height=200)

    # Data stats
    with st.expander("Data Statistics"):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Rows", len(filtered_df))
        with col2:
            st.metric("Time Span",
                      f"{(filtered_df['timestamp'].max() - filtered_df['timestamp'].min()).total_seconds():.1f}s"
                      if len(filtered_df) > 1 else "N/A")
        with col3:
            st.metric("Labels", len(filtered_df["label"].unique()))

        # Show label distribution
        st.markdown("**Label Distribution:**")
        label_counts = filtered_df["label"].value_counts()
        st.bar_chart(label_counts)

    # Format selection
    output_format = st.radio(
        "Data Format for Prompt",
        options=["JSON", "CSV", "Summary"],
        horizontal=True,
        key=f"{key}_format"
    )

    return {
        "session_id": selected_session,
        "labels": selected_labels,
        "sample_size": sample_size,
        "format": output_format,
        "dataframe": display_df
    }


def format_data_for_prompt(config: dict[str, Any]) -> str:
    """Format the selected data for inclusion in prompts.

    Args:
        config: Configuration from render_data_viewer

    Returns:
        Formatted string for prompt inclusion
    """
    df = config.get("dataframe")
    if df is None or df.empty:
        return "[No data available]"

    fmt = config.get("format", "JSON")

    if fmt == "JSON":
        return df.to_json(orient="records", date_format="iso", indent=2)
    elif fmt == "CSV":
        return df.to_csv(index=False)
    else:  # Summary
        summary_parts = [
            f"Session: {config.get('session_id', 'Unknown')}",
            f"Rows: {len(df)}",
            f"Time Range: {df['timestamp'].min()} to {df['timestamp'].max()}",
            f"Labels: {', '.join(df['label'].unique())}",
            "",
            "Accelerometer Stats:",
            f"  X: mean={df['accel_x'].mean():.2f}, std={df['accel_x'].std():.2f}",
            f"  Y: mean={df['accel_y'].mean():.2f}, std={df['accel_y'].std():.2f}",
            f"  Z: mean={df['accel_z'].mean():.2f}, std={df['accel_z'].std():.2f}",
            "",
            "Gyroscope Stats:",
            f"  X: mean={df['gyro_x'].mean():.2f}, std={df['gyro_x'].std():.2f}",
            f"  Y: mean={df['gyro_y'].mean():.2f}, std={df['gyro_y'].std():.2f}",
            f"  Z: mean={df['gyro_z'].mean():.2f}, std={df['gyro_z'].std():.2f}",
        ]
        return "\n".join(summary_parts)
