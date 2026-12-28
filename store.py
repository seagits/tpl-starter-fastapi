"""Where messages are kept. Both classes have the same methods, so app.py does not care which is used."""

from collections import deque
from datetime import datetime, timezone

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

LIMIT = 20

SCHEMA = """
CREATE TABLE IF NOT EXISTS guestbook_messages (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       TEXT NOT NULL,
    body       TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def show_time(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%d %b %Y, %H:%M UTC")


class MemoryStore:
    """Default. Messages are lost on restart and are not shared between replicas."""

    label = "Memory"

    def __init__(self):
        self._messages = deque(maxlen=LIMIT)

    def open(self): ...

    def close(self): ...

    def add(self, name: str, body: str) -> None:
        created = show_time(datetime.now(timezone.utc))
        self._messages.appendleft({"name": name, "body": body, "created_at": created})

    def recent(self) -> list[dict]:
        return list(self._messages)


class PostgresStore:
    label = "Postgres"

    def __init__(self, url: str):
        self._pool = ConnectionPool(
            url,
            min_size=1,
            max_size=5,
            timeout=5,
            reconnect_timeout=5,  # after an outage, try again on the next request
            open=False,
            check=ConnectionPool.check_connection,
            kwargs={"row_factory": dict_row, "connect_timeout": 5},
        )
        self._ready = False

    def open(self):
        self._pool.open(wait=False)  # start even if the database is still coming up

    def close(self):
        self._pool.close()

    def _create_table(self, conn) -> None:
        if not self._ready:
            # The lock stops two replicas from creating the table at the same moment.
            conn.execute("SELECT pg_advisory_xact_lock(724001)")
            conn.execute(SCHEMA)
            conn.commit()
            self._ready = True

    def add(self, name: str, body: str) -> None:
        with self._pool.connection() as conn:
            self._create_table(conn)
            conn.execute(
                "INSERT INTO guestbook_messages (name, body) VALUES (%s, %s)", (name, body)
            )

    def recent(self) -> list[dict]:
        with self._pool.connection() as conn:
            self._create_table(conn)
            rows = conn.execute(
                "SELECT name, body, created_at FROM guestbook_messages ORDER BY id DESC LIMIT %s",
                (LIMIT,),
            ).fetchall()
        return [{**row, "created_at": show_time(row["created_at"])} for row in rows]
