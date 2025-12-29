"""Database Connection Management

Handles SQLModel session creation and database initialization.
"""

from contextlib import contextmanager
from typing import Generator

from sqlmodel import SQLModel, Session, create_engine, select

# Default to SQLite file in project root
DATABASE_URL = "sqlite:///ski_coach_playground.db"

engine = create_engine(DATABASE_URL, echo=False)


def init_db():
    """Initialize the database, creating all tables."""
    SQLModel.metadata.create_all(engine)


def get_session() -> Session:
    """Get a new database session.

    Returns:
        SQLModel Session
    """
    return Session(engine)


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of operations.

    Usage:
        with session_scope() as session:
            session.add(item)
            session.commit()
    """
    session = Session(engine)
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def seed_mock_data():
    """Seed the database with mock IMU data if empty."""
    from .models import IMUData, create_mock_imu_data

    with session_scope() as session:
        # Check if data already exists
        existing = session.exec(select(IMUData).limit(1)).first()
        if existing:
            return

        # Create mock data
        mock_data = create_mock_imu_data()
        for record in mock_data:
            session.add(record)


def load_imu_data(
    session: Session,
    session_id: str | None = None,
    start_time=None,
    end_time=None,
    labels: list[str] | None = None
):
    """Load IMU data with optional filters.

    This matches your existing query pattern:
    Session.exec(select(IMUData).where(*conditions).order_by(IMUData.timestamp)).all()

    Args:
        session: Database session
        session_id: Filter by session ID
        start_time: Filter by minimum timestamp
        end_time: Filter by maximum timestamp
        labels: Filter by label values

    Returns:
        List of IMUData records
    """
    from .models import IMUData

    conditions = []

    if session_id:
        conditions.append(IMUData.session_id == session_id)
    if start_time:
        conditions.append(IMUData.timestamp >= start_time)
    if end_time:
        conditions.append(IMUData.timestamp <= end_time)
    if labels:
        conditions.append(IMUData.label.in_(labels))

    query = select(IMUData)
    if conditions:
        query = query.where(*conditions)
    query = query.order_by(IMUData.timestamp)

    return session.exec(query).all()
