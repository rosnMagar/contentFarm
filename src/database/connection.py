"""
Database connection handling.
"""

import os
import sqlite3
from contextlib import contextmanager
from typing import Optional

from utils.logger import setup_logger

logger = setup_logger("database", level="INFO")

DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "contentfarm.db")


class Connection:
    """SQLite connection manager with foreign key enforcement."""
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_schema()
        logger.info(f"Database initialized: {self.db_path}")
    
    def _init_schema(self):
        """Initialize database schema from schema.sql."""
        schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
        
        with open(schema_path, "r") as f:
            schema_sql = f.read()
        
        with self.get_connection() as conn:
            conn.executescript(schema_sql)
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections with FK enforcement."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()


# Global connection instance
_connection: Optional[Connection] = None


def get_connection(db_path: str = None) -> Connection:
    """Get or create the global connection instance."""
    global _connection
    if _connection is None:
        _connection = Connection(db_path)
    return _connection
