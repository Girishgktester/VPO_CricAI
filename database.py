import os
import sqlite3
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

load_dotenv()


def get_connection():
    """Open the configured SQLite database in read-only mode."""
    database_path = os.getenv("DATABASE_PATH")
    if not database_path:
        raise ValueError("DATABASE_PATH is not set in the .env file.")

    path = Path(database_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database file was not found: {path}")

    database_uri = f"file:{quote(path.as_posix(), safe='/:')}?mode=ro"
    connection = sqlite3.connect(database_uri, uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def run_query(sql, parameters=()):
    """Run a read-only query and return rows as dictionaries."""
    connection = get_connection()
    try:
        rows = connection.execute(sql, parameters).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()
