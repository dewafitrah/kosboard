"""Database layer: one SQLite table behind the TaskRepository interface."""
import sqlite3
import threading
from abc import ABC, abstractmethod

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    title  TEXT NOT NULL,
    owner  TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'TODO'
           CHECK (status IN ('TODO', 'IN_PROGRESS', 'DONE'))
)
"""


class TaskRepository(ABC):
    """A task is a dict with keys: id, title, owner, status."""

    @abstractmethod
    def find_all(self) -> list[dict]:
        """Return all tasks ordered by id."""

    @abstractmethod
    def save(self, task: dict) -> dict:
        """Insert if task has no id, else update. Return the stored task."""

    @abstractmethod
    def update_status(self, task_id: int, status: str) -> dict | None:
        """Return the updated task, or None if the id does not exist."""

    @abstractmethod
    def delete(self, task_id: int) -> bool:
        """Return True if a task was deleted."""


class SqliteTaskRepository(TaskRepository):
    def __init__(self, path="board.db"):
        self._lock = threading.RLock()  # one connection shared by all threads
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock, self._db:      # 'with self._db' commits or rolls back
            self._db.execute(SCHEMA)

    def _find(self, task_id):
        row = self._db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row) if row else None

    def find_all(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM tasks ORDER BY id").fetchall()
            return [dict(r) for r in rows]

    def save(self, task: dict) -> dict:
        values = (task["title"], task.get("owner", ""), task.get("status", "TODO"))
        with self._lock, self._db:
            task_id = task.get("id")
            if task_id is None:
                cur = self._db.execute(
                    "INSERT INTO tasks (title, owner, status) VALUES (?, ?, ?)", values)
                task_id = cur.lastrowid
            else:
                self._db.execute(
                    "UPDATE tasks SET title = ?, owner = ?, status = ? WHERE id = ?",
                    values + (task_id,))
            saved = self._find(task_id)
            if saved is None:
                raise KeyError(f"No task with id {task_id}")
            return saved

    def update_status(self, task_id: int, status: str) -> dict | None:
        with self._lock, self._db:
            self._db.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
            return self._find(task_id)

    def delete(self, task_id: int) -> bool:
        with self._lock, self._db:
            return self._db.execute("DELETE FROM tasks WHERE id = ?", (task_id,)).rowcount > 0

    def close(self):
        with self._lock:
            self._db.close()