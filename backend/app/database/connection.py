import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path


@contextmanager
def connect(path: Path, *, create: bool = False, write: bool = False) -> Iterator[sqlite3.Connection]:
    mode = "rwc" if create else "rw"
    database_uri = f"{path.as_uri()}?mode={mode}"
    with closing(sqlite3.connect(database_uri, uri=True, autocommit=True)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        # Closing the connection rolls back an unfinished transaction on error.
        yield connection
        connection.execute("COMMIT")


def initialize_database(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    check_database(path, create=True)


def check_database(path: Path, *, create: bool = False) -> None:
    with connect(path, create=create) as connection:
        # Reading the schema also detects files that are not valid SQLite databases.
        connection.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone()
