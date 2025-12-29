"""SQLModel Database Models

Defines all database tables for the AI Ski Coach Playground.
"""

from datetime import datetime
from typing import Optional
import json

from sqlmodel import SQLModel, Field, Relationship


class Workflow(SQLModel, table=True):
    """Stores workflow configurations (nodes and edges)."""
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    description: str = ""

    # Store nodes and edges as JSON strings
    nodes_json: str = "[]"
    edges_json: str = "[]"

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    agent_nodes: list["AgentNode"] = Relationship(back_populates="workflow")
    run_logs: list["RunLog"] = Relationship(back_populates="workflow")

    @property
    def nodes(self) -> list[dict]:
        return json.loads(self.nodes_json)

    @nodes.setter
    def nodes(self, value: list[dict]):
        self.nodes_json = json.dumps(value)

    @property
    def edges(self) -> list[dict]:
        return json.loads(self.edges_json)

    @edges.setter
    def edges(self, value: list[dict]):
        self.edges_json = json.dumps(value)


class AgentNode(SQLModel, table=True):
    """Stores individual agent configurations within a workflow."""
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    workflow_id: Optional[int] = Field(default=None, foreign_key="workflow.id")

    node_id: str = Field(index=True)  # Unique ID within the workflow
    name: str
    node_type: str = "agent"  # "data_source", "agent", "output"

    # Prompt configuration
    system_message: str = ""
    human_message: str = ""

    # Model configuration
    model_name: str = ""
    temperature: float = 0.7
    max_tokens: int = 2000

    # Position in the visual editor
    position_x: float = 0.0
    position_y: float = 0.0

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    workflow: Optional[Workflow] = Relationship(back_populates="agent_nodes")


class RunLog(SQLModel, table=True):
    """Stores execution logs for workflow runs."""
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    workflow_id: Optional[int] = Field(default=None, foreign_key="workflow.id")

    run_id: str = Field(index=True)  # Unique run identifier
    node_id: str  # Which node produced this log
    node_name: str

    # Model info
    model_name: str

    # Input/Output
    system_message: str = ""
    human_message: str = ""
    output: str = ""

    # Metrics
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    execution_time_ms: float = 0.0

    # Status
    status: str = "success"  # "success", "error"
    error_message: str = ""

    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    workflow: Optional[Workflow] = Relationship(back_populates="run_logs")


class IMUData(SQLModel, table=True):
    """Mock IMU sensor data for skiing/snowboarding analysis.

    This is sample data structure - replace with real DB connection later.
    """
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: str = Field(index=True)
    timestamp: datetime = Field(index=True)

    # Accelerometer data (m/s^2)
    accel_x: float = 0.0
    accel_y: float = 0.0
    accel_z: float = 0.0

    # Gyroscope data (rad/s)
    gyro_x: float = 0.0
    gyro_y: float = 0.0
    gyro_z: float = 0.0

    # Optional metadata
    label: str = ""  # e.g., "carve_left", "jump", "stop"
    notes: str = ""


def create_mock_imu_data() -> list[IMUData]:
    """Create sample IMU data for testing.

    Returns:
        List of mock IMUData records
    """
    import random
    from datetime import timedelta

    data = []
    base_time = datetime.utcnow()
    session_id = "demo_session_001"

    labels = ["straight", "carve_left", "carve_right", "stop", "jump"]

    for i in range(100):
        timestamp = base_time + timedelta(milliseconds=i * 100)
        label = labels[i // 20]  # Change label every 20 samples

        # Generate realistic-ish sensor data
        data.append(IMUData(
            session_id=session_id,
            timestamp=timestamp,
            accel_x=random.uniform(-2, 2),
            accel_y=random.uniform(-1, 1),
            accel_z=random.uniform(9.5, 10.5),  # Gravity
            gyro_x=random.uniform(-0.5, 0.5),
            gyro_y=random.uniform(-0.5, 0.5),
            gyro_z=random.uniform(-1, 1),
            label=label,
            notes=f"Sample {i}"
        ))

    return data
