import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


LOG_STATUSES = ("pending", "in_progress", "resolved")


class AppDatabase:
    def __init__(self, path: Path, legacy_log_path: Optional[Path] = None) -> None:
        self.path = path
        self.legacy_log_path = legacy_log_path

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('user', 'admin')),
                    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    csrf_token TEXT NOT NULL,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS logs (
                    request_id TEXT PRIMARY KEY,
                    received_at TEXT NOT NULL,
                    message TEXT NOT NULL,
                    category TEXT NOT NULL,
                    requested_capability TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'in_progress', 'resolved')),
                    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
                    payload TEXT NOT NULL
                );
                """
            )
        self.migrate_legacy_logs()

    def migrate_legacy_logs(self) -> None:
        if self.legacy_log_path is None or not self.legacy_log_path.exists():
            return
        with self.legacy_log_path.open(encoding="utf-8") as file:
            content = json.load(file)
        for record in content.get("requests", []):
            status = record.get("review_status", "pending")
            if status not in LOG_STATUSES:
                status = "pending"
            self.insert_log(record, status=status)

    def insert_log(self, record: dict, status: Optional[str] = None) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO logs (
                    request_id, received_at, message, category,
                    requested_capability, status, payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["request_id"],
                    record["received_at"],
                    record["message"],
                    record.get("category", "unmapped_request"),
                    record.get("requested_capability", "other"),
                    status or record.get("review_status", "pending"),
                    json.dumps(record, ensure_ascii=False),
                ),
            )

    def log_summary(self) -> dict:
        with self.connect() as connection:
            by_category = connection.execute(
                "SELECT category, COUNT(*) AS count FROM logs GROUP BY category"
            ).fetchall()
            by_capability = connection.execute(
                """
                SELECT requested_capability, COUNT(*) AS count
                FROM logs GROUP BY requested_capability
                """
            ).fetchall()
            by_status = connection.execute(
                "SELECT status, COUNT(*) AS count FROM logs GROUP BY status"
            ).fetchall()
            tagged = connection.execute(
                "SELECT COUNT(*) FROM logs WHERE category_id IS NOT NULL"
            ).fetchone()[0]
            total = connection.execute("SELECT COUNT(*) FROM logs").fetchone()[0]
        category_counts = {row["category"]: row["count"] for row in by_category}
        return {
            "total": total,
            "unmapped_request": category_counts.get("unmapped_request", 0),
            "tagged": tagged,
            "by_category": category_counts,
            "by_capability": {
                row["requested_capability"]: row["count"] for row in by_capability
            },
            "by_status": {row["status"]: row["count"] for row in by_status},
        }

    def list_logs(self, status: Optional[str] = None) -> list[dict]:
        query = """
            SELECT logs.*, categories.name AS tag_name
            FROM logs
            LEFT JOIN categories ON categories.id = logs.category_id
        """
        parameters = ()
        if status:
            query += " WHERE logs.status = ?"
            parameters = (status,)
        query += " ORDER BY logs.received_at DESC"
        with self.connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        now = datetime.now(timezone.utc).date()
        results = []
        for row in rows:
            received_at = datetime.fromisoformat(row["received_at"].replace("Z", "+00:00"))
            if received_at.tzinfo is None:
                received_at = received_at.replace(tzinfo=timezone.utc)
            payload = json.loads(row["payload"])
            payload["review_status"] = row["status"]
            payload["admin_tag"] = row["tag_name"]
            results.append({
                "request_id": row["request_id"],
                "received_at": row["received_at"],
                "days_ago": max(
                    0, (now - received_at.astimezone(timezone.utc).date()).days
                ),
                "category": row["category"],
                "requested_capability": row["requested_capability"],
                "status": row["status"],
                "tag": row["tag_name"],
                "message": row["message"],
                "json": payload,
            })
        return results

    def update_log_status(self, request_id: str, status: str) -> bool:
        if status not in LOG_STATUSES:
            raise ValueError("Invalid log status.")
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE logs SET status = ? WHERE request_id = ?",
                (status, request_id),
            )
        return cursor.rowcount > 0

    def update_log_tag(self, request_id: str, category_id: Optional[int]) -> bool:
        with self.connect() as connection:
            if category_id is not None:
                category = connection.execute(
                    "SELECT 1 FROM categories WHERE id = ?", (category_id,)
                ).fetchone()
                if category is None:
                    raise ValueError("Category not found.")
            cursor = connection.execute(
                "UPDATE logs SET category_id = ? WHERE request_id = ?",
                (category_id, request_id),
            )
        return cursor.rowcount > 0

    def list_categories(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT id, name FROM categories ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return [dict(row) for row in rows]

    def create_category(self, name: str) -> int:
        normalized = name.strip()
        if not normalized or len(normalized) > 40:
            raise ValueError("Category name must contain 1 to 40 characters.")
        try:
            with self.connect() as connection:
                cursor = connection.execute(
                    "INSERT INTO categories (name, created_at) VALUES (?, ?)",
                    (normalized, datetime.now(timezone.utc).isoformat()),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError("Category already exists.") from error
        return cursor.lastrowid

    def rename_category(self, category_id: int, name: str) -> bool:
        normalized = name.strip()
        if not normalized or len(normalized) > 40:
            raise ValueError("Category name must contain 1 to 40 characters.")
        try:
            with self.connect() as connection:
                cursor = connection.execute(
                    "UPDATE categories SET name = ? WHERE id = ?",
                    (normalized, category_id),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError("Category already exists.") from error
        return cursor.rowcount > 0

    def delete_category(self, category_id: int) -> bool:
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM categories WHERE id = ?", (category_id,)
            )
        return cursor.rowcount > 0

    def create_user(
        self, username: str, password_hash: str, role: str
    ) -> int:
        normalized = username.strip()
        if len(normalized) < 3 or len(normalized) > 64:
            raise ValueError("Username must contain 3 to 64 characters.")
        if role not in ("user", "admin"):
            raise ValueError("Invalid user role.")
        try:
            with self.connect() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO users (username, password_hash, role, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (normalized, password_hash, role, datetime.now(timezone.utc).isoformat()),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError("Username already exists.") from error
        return cursor.lastrowid

    def get_user(self, username: str) -> Optional[dict]:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT id, username, password_hash, role, is_active
                FROM users WHERE username = ?
                """,
                (username.strip(),),
            ).fetchone()
        return dict(row) if row else None

    def list_users(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT id, username, role, is_active, created_at FROM users ORDER BY username"
            ).fetchall()
        return [dict(row) for row in rows]

    def update_user_access(
        self,
        user_id: int,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> bool:
        if role is not None and role not in ("user", "admin"):
            raise ValueError("Invalid user role.")
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = connection.execute(
                "SELECT role, is_active FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if user is None:
                return False
            new_role = role or user["role"]
            new_active = user["is_active"] if is_active is None else int(is_active)
            loses_admin_access = (
                user["role"] == "admin"
                and user["is_active"]
                and (new_role != "admin" or not new_active)
            )
            if loses_admin_access:
                other_admins = connection.execute(
                    """
                    SELECT COUNT(*) FROM users
                    WHERE role = 'admin' AND is_active = 1 AND id != ?
                    """,
                    (user_id,),
                ).fetchone()[0]
                if other_admins == 0:
                    raise ValueError("The last active admin cannot be demoted or disabled.")
            connection.execute(
                "UPDATE users SET role = ?, is_active = ? WHERE id = ?",
                (new_role, new_active, user_id),
            )
            if not new_active:
                connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        return True

    def update_user_password(self, user_id: int, password_hash: str) -> bool:
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (password_hash, user_id),
            )
            if cursor.rowcount:
                connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        return cursor.rowcount > 0

    def save_session(
        self, token_hash: str, csrf_token: str, user_id: int, expires_at: str
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO sessions (token_hash, csrf_token, user_id, expires_at)
                VALUES (?, ?, ?, ?)
                """,
                (token_hash, csrf_token, user_id, expires_at),
            )

    def get_session(self, token_hash: str) -> Optional[dict]:
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT users.id, users.username, users.role, sessions.csrf_token
                FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ? AND sessions.expires_at > ?
                    AND users.is_active = 1
                """,
                (token_hash, now),
            ).fetchone()
        return dict(row) if row else None

    def delete_session(self, token_hash: str) -> None:
        with self.connect() as connection:
            connection.execute(
                "DELETE FROM sessions WHERE token_hash = ?", (token_hash,)
            )

    def delete_user_sessions(self, user_id: int) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
