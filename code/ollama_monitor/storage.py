import sqlite3
from pathlib import Path


def open_database(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS measurements (
            timestamp REAL NOT NULL,
            source TEXT NOT NULL,
            metric TEXT NOT NULL,
            value REAL NOT NULL,
            PRIMARY KEY (source, metric, timestamp)
        );
        CREATE TABLE IF NOT EXISTS collector_status (
            source TEXT PRIMARY KEY,
            timestamp REAL NOT NULL,
            error TEXT
        );
        """
    )
    return connection


def record_collection(
    connection: sqlite3.Connection,
    source: str,
    timestamp: float,
    measurements: dict[str, float],
    error: str | None = None,
) -> None:
    with connection:
        connection.executemany(
            "INSERT INTO measurements (timestamp, source, metric, value) VALUES (?, ?, ?, ?)",
            [(timestamp, source, metric, value) for metric, value in measurements.items()],
        )
        connection.execute(
            """
            INSERT INTO collector_status (source, timestamp, error) VALUES (?, ?, ?)
            ON CONFLICT(source) DO UPDATE SET timestamp = excluded.timestamp, error = excluded.error
            """,
            (source, timestamp, error),
        )


def history(
    connection: sqlite3.Connection, source: str, metric: str, since: float
) -> list[tuple[float, float]]:
    return connection.execute(
        """
        SELECT timestamp, value FROM measurements
        WHERE source = ? AND metric = ? AND timestamp >= ?
        ORDER BY timestamp
        """,
        (source, metric, since),
    ).fetchall()


def status(connection: sqlite3.Connection, source: str) -> tuple[float, str | None] | None:
    return connection.execute(
        "SELECT timestamp, error FROM collector_status WHERE source = ?", (source,)
    ).fetchone()
