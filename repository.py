import os
import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor

load_dotenv()

def get_db_path() -> Path:
    return Path(os.getenv("TASKS_DB_PATH", str(Path(__file__).resolve().parent / "tasks.db")))


SEED_TASKS = [
    {"id": 1, "title": "Buy milk", "done": False},
    {"id": 2, "title": "Walk the dog", "done": True},
    {"id": 3, "title": "Finish W2 assignment", "done": False},
]


class TaskRepository:
    def initialize(self) -> None:
        raise NotImplementedError

    def list_tasks(self, done: Optional[bool] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        raise NotImplementedError

    def create_task(self, title: str) -> Dict[str, Any]:
        raise NotImplementedError

    def update_task(self, task_id: int, title: Optional[str], done: Optional[bool]) -> Optional[Dict[str, Any]]:
        raise NotImplementedError

    def delete_task(self, task_id: int) -> bool:
        raise NotImplementedError

    def get_stats(self) -> Dict[str, int]:
        raise NotImplementedError

    def reset_tasks(self) -> List[Dict[str, Any]]:
        raise NotImplementedError


class SQLiteTaskRepository(TaskRepository):
    def __init__(self) -> None:
        self.db_path = get_db_path()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    done BOOLEAN NOT NULL DEFAULT 0
                )
                """
            )
            count = connection.execute("SELECT COUNT(*) AS count FROM tasks").fetchone()["count"]
            if count == 0:
                connection.executemany(
                    "INSERT INTO tasks (id, title, done) VALUES (?, ?, ?)",
                    [(task["id"], task["title"], int(task["done"])) for task in SEED_TASKS],
                )
            connection.commit()

    def list_tasks(self, done=None, search=None) -> List[Dict[str, Any]]:
        query = "SELECT id, title, done FROM tasks"
        params = []
        filters = []

        if done is not None:
            filters.append("done = ?")
            params.append(1 if done else 0)
        if search:
            filters.append("lower(title) LIKE ?")
            params.append(f"%{search.lower()}%")
        if filters:
            query += " WHERE " + " AND ".join(filters)
        query += " ORDER BY id"

        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [{"id": row["id"], "title": row["title"], "done": bool(row["done"])} for row in rows]

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, title, done FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()
        if row is None:
            return None
        return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}

    def create_task(self, title: str) -> Dict[str, Any]:
        with self._connect() as connection:
            cursor = connection.execute("INSERT INTO tasks (title, done) VALUES (?, ?)", (title, 0))
            connection.commit()
            task_id = cursor.lastrowid
        return {"id": task_id, "title": title, "done": False}

    def update_task(self, task_id: int, title: Optional[str], done: Optional[bool]) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            existing = connection.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if existing is None:
                return None

            updates = []
            values = []
            if title is not None:
                updates.append("title = ?")
                values.append(title)
            if done is not None:
                updates.append("done = ?")
                values.append(1 if done else 0)
            values.append(task_id)
            connection.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?", values)
            connection.commit()
            row = connection.execute("SELECT id, title, done FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}

    def delete_task(self, task_id: int) -> bool:
        with self._connect() as connection:
            existing = connection.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if existing is None:
                return False
            connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            connection.commit()
        return True

    def get_stats(self) -> Dict[str, int]:
        with self._connect() as connection:
            total = connection.execute("SELECT COUNT(*) AS count FROM tasks").fetchone()["count"]
            done = connection.execute("SELECT COUNT(*) AS count FROM tasks WHERE done = 1").fetchone()["count"]
        return {"total": total, "done": done, "open": total - done}

    def reset_tasks(self) -> List[Dict[str, Any]]:
        with self._connect() as connection:
            connection.execute("DELETE FROM tasks")
            connection.executemany(
                "INSERT INTO tasks (id, title, done) VALUES (?, ?, ?)",
                [(task["id"], task["title"], int(task["done"])) for task in SEED_TASKS],
            )
            connection.commit()
        return [t.copy() for t in SEED_TASKS]


class PostgresTaskRepository(TaskRepository):
    def __init__(self, database_url: Optional[str] = None) -> None:
        self.database_url = database_url or os.getenv("DATABASE_URL")

    def _connect(self):
        return psycopg2.connect(self.database_url)

    def initialize(self) -> None:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        id SERIAL PRIMARY KEY,
                        title TEXT NOT NULL,
                        done BOOLEAN NOT NULL DEFAULT FALSE
                    )
                    """
                )
                cursor.execute("SELECT COUNT(*) FROM tasks")
                count = cursor.fetchone()[0]
                if count == 0:
                    cursor.executemany(
                        "INSERT INTO tasks (id, title, done) VALUES (%s, %s, %s)",
                        [(task["id"], task["title"], task["done"]) for task in SEED_TASKS],
                    )
            connection.commit()

    def list_tasks(self, done=None, search=None) -> List[Dict[str, Any]]:
        query = "SELECT id, title, done FROM tasks"
        params = []
        filters = []

        if done is not None:
            filters.append("done = %s")
            params.append(done)
        if search:
            filters.append("LOWER(title) LIKE %s")
            params.append(f"%{search.lower()}%")
        if filters:
            query += " WHERE " + " AND ".join(filters)
        query += " ORDER BY id"

        connection = self._connect()
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
        connection.close()
        return [{"id": row["id"], "title": row["title"], "done": bool(row["done"])} for row in rows]

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        connection = self._connect()
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SELECT id, title, done FROM tasks WHERE id = %s", (task_id,))
            row = cursor.fetchone()
        connection.close()
        if row is None:
            return None
        return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}

    def create_task(self, title: str) -> Dict[str, Any]:
        connection = self._connect()
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("INSERT INTO tasks (title, done) VALUES (%s, %s) RETURNING id", (title, False))
            task_id = cursor.fetchone()["id"]
            connection.commit()
        connection.close()
        return {"id": task_id, "title": title, "done": False}

    def update_task(self, task_id: int, title: Optional[str], done: Optional[bool]) -> Optional[Dict[str, Any]]:
        connection = self._connect()
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SELECT id FROM tasks WHERE id = %s", (task_id,))
            if cursor.fetchone() is None:
                connection.close()
                return None

            updates = []
            values = []
            if title is not None:
                updates.append("title = %s")
                values.append(title)
            if done is not None:
                updates.append("done = %s")
                values.append(done)
            values.append(task_id)
            cursor.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE id = %s", values)
            connection.commit()
            cursor.execute("SELECT id, title, done FROM tasks WHERE id = %s", (task_id,))
            row = cursor.fetchone()
        connection.close()
        return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}

    def delete_task(self, task_id: int) -> bool:
        connection = self._connect()
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM tasks WHERE id = %s", (task_id,))
            if cursor.fetchone() is None:
                connection.close()
                return False
            cursor.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
            connection.commit()
        connection.close()
        return True

    def get_stats(self) -> Dict[str, int]:
        connection = self._connect()
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM tasks")
            total = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM tasks WHERE done = TRUE")
            done = cursor.fetchone()[0]
        connection.close()
        return {"total": total, "done": done, "open": total - done}

    def reset_tasks(self) -> List[Dict[str, Any]]:
        connection = self._connect()
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM tasks")
            cursor.executemany(
                "INSERT INTO tasks (id, title, done) VALUES (%s, %s, %s)",
                [(task["id"], task["title"], task["done"]) for task in SEED_TASKS],
            )
            connection.commit()
        connection.close()
        return [t.copy() for t in SEED_TASKS]


def get_repository() -> TaskRepository:
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return PostgresTaskRepository(database_url)
    return SQLiteTaskRepository()
