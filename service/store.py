"""Task storage in one SQLite file, so results survive a restart."""

import sqlite3
import threading
import uuid
from contextlib import closing

from hello_agent.agent import AgentResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    task TEXT NOT NULL,
    status TEXT NOT NULL,
    answer TEXT,
    error TEXT,
    steps INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cost_usd REAL
)
"""


class TaskStore:
    def __init__(self, path: str):
        self.path = path
        # Two services on one file would mark each other's tasks as interrupted.
        # The operating system releases this lock even after a crash.
        self._process_lock = sqlite3.connect(
            f"{path}.lock", timeout=0, isolation_level=None, check_same_thread=False
        )
        try:
            self._process_lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as error:
            self._process_lock.close()
            raise RuntimeError(f"Another service is already using {path}") from error
        self._add_lock = threading.Lock()
        self._execute(SCHEMA)

    def close(self) -> None:
        self._process_lock.close()

    def _execute(self, sql: str, values: tuple = ()) -> list[dict]:
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.row_factory = sqlite3.Row
            return [dict(row) for row in connection.execute(sql, values).fetchall()]

    def fail_unfinished(self) -> None:
        """Called at startup: nothing can still be working on these tasks."""
        self._execute(
            "UPDATE tasks SET status = 'failed', error = 'interrupted' "
            "WHERE status IN ('queued', 'running')"
        )

    def add(self, task: str, max_unfinished: int) -> dict | None:
        """Save a new task, or return None when too many are unfinished."""
        with self._add_lock:
            unfinished = self._execute(
                "SELECT COUNT(*) AS n FROM tasks WHERE status IN ('queued', 'running')"
            )[0]["n"]
            if unfinished >= max_unfinished:
                return None
            task_id = uuid.uuid4().hex
            self._execute(
                "INSERT INTO tasks (id, task, status) VALUES (?, ?, 'queued')", (task_id, task)
            )
        return self.get(task_id)

    def get(self, task_id: str) -> dict | None:
        rows = self._execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        return rows[0] if rows else None

    def mark_running(self, task_id: str) -> None:
        self._execute("UPDATE tasks SET status = 'running' WHERE id = ?", (task_id,))

    def save_error(self, task_id: str, error: str) -> None:
        self._execute("UPDATE tasks SET status = 'failed', error = ? WHERE id = ?", (error, task_id))

    def save_result(self, task_id: str, result: AgentResult) -> None:
        succeeded = result.stop_reason == "end_turn"
        self._execute(
            "UPDATE tasks SET status = ?, answer = ?, error = ?, steps = ?, "
            "input_tokens = ?, output_tokens = ?, cost_usd = ? WHERE id = ?",
            (
                "succeeded" if succeeded else "failed",
                result.answer,
                None if succeeded else result.stop_reason,
                result.steps,
                result.input_tokens,
                result.output_tokens,
                result.cost,
                task_id,
            ),
        )
