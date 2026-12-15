"""Shared SQLite connection handling for repository classes."""
from contextlib import contextmanager
import sqlite3

from database.connection import connect


class SQLiteRepository:
    """Base class providing consistent transaction-safe, row-based connections."""

    def __init__(self, db_path=None):
        self.db_path = db_path

    @contextmanager
    def _connect(self):
        manager = connect(self.db_path) if self.db_path else connect()
        with manager as conn:
            conn.row_factory = sqlite3.Row
            yield conn
