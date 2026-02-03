"""
SQLite database engine and session management.

This module provides database connectivity and session management
using SQLModel (Pydantic + SQLAlchemy).
"""

import os
from pathlib import Path
from contextlib import contextmanager
from typing import Generator
from sqlmodel import SQLModel, create_engine, Session

from quiz_builder.models import DatabaseError


# Database configuration
DB_DIR = Path("data")
DB_FILE = DB_DIR / "quizzes.db"
DB_URL = f"sqlite:///{DB_FILE}"

# Create engine with connection pooling
# check_same_thread=False allows FastAPI to use the engine across threads
engine = create_engine(
    DB_URL,
    echo=False,  # Set to True for SQL query logging
    connect_args={"check_same_thread": False},
)


def init_db() -> None:
    """
    Initialize the database by creating all tables.
    
    This function creates the data/ directory if it doesn't exist
    and creates all tables defined in SQLModel models.
    
    Should be called once at application startup.
    
    Raises:
        DatabaseError: If database initialization fails
    
    Example:
        >>> from quiz_builder.database import init_db
        >>> init_db()
    """
    try:
        # Create data directory if it doesn't exist
        DB_DIR.mkdir(parents=True, exist_ok=True)
        
        # Create all tables
        SQLModel.metadata.create_all(engine)
        
    except Exception as e:
        raise DatabaseError(f"Failed to initialize database: {e}")


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """
    Context manager for database sessions.
    
    This ensures proper session lifecycle:
    - Opens a new session
    - Commits on success
    - Rolls back on error
    - Always closes the session
    
    Yields:
        Session: SQLModel session for database operations
    
    Raises:
        DatabaseError: If session operations fail
    
    Example:
        >>> from quiz_builder.database import get_session
        >>> from quiz_builder.models import QuizHistory
        >>> 
        >>> with get_session() as session:
        ...     history = QuizHistory(topic="Test", ...)
        ...     session.add(history)
        ...     session.commit()
    """
    session = Session(engine)
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        raise DatabaseError(f"Database operation failed: {e}")
    finally:
        session.close()


def get_db_path() -> Path:
    """
    Get the database file path.
    
    Useful for backup, migration, or debugging.
    
    Returns:
        Path: Absolute path to the SQLite database file
    """
    return DB_FILE.absolute()


def clear_database() -> None:
    """
    Clear all data from the database.
    
    WARNING: This drops all tables and recreates them.
    Use only for testing or development.
    
    Raises:
        DatabaseError: If database clearing fails
    """
    try:
        SQLModel.metadata.drop_all(engine)
        SQLModel.metadata.create_all(engine)
    except Exception as e:
        raise DatabaseError(f"Failed to clear database: {e}")
