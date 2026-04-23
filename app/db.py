from __future__ import annotations

"""Єдина SQLite база універсального бота.

Що лежить у БД:
- users: користувачі та їх ролі
- autopost_profiles: профілі автопостингу (це заміна 4 окремих медіа-ботів)
- ai_jobs: черга/історія AI задач
- transfer_tasks: задачі переносу контенту
- saas_clients: клієнти SaaS модуля

Якщо хочеш додати новий модуль — найчастіше починати треба саме з цього файлу.
"""

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class AutopostProfile:
    id: int
    owner_user_id: int
    name: str
    channel_id: str
    photo_folder: str
    video_folder: str
    publish_mode: str
    interval_minutes: int
    caption: str
    enabled: bool
    last_post_type: str
    last_sent_at: Optional[str]
    last_sent_filename: Optional[str]


class Database:
    """Тонка обгортка над sqlite3 для всіх модулів бота."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self._setup()

    def _setup(self) -> None:
        with self.connection:
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    nickname TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS autopost_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_user_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    photo_folder TEXT NOT NULL,
                    video_folder TEXT NOT NULL,
                    publish_mode TEXT NOT NULL,
                    interval_minutes INTEGER NOT NULL DEFAULT 60,
                    caption TEXT NOT NULL DEFAULT '',
                    enabled INTEGER NOT NULL DEFAULT 0,
                    last_post_type TEXT NOT NULL DEFAULT 'none',
                    last_sent_at TEXT,
                    last_sent_filename TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    job_type TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'queued',
                    provider TEXT,
                    result_path TEXT,
                    error_message TEXT,
                    started_at TEXT,
                    completed_at TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS transfer_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    source_chat TEXT NOT NULL,
                    target_chat TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'draft',
                    message_limit INTEGER NOT NULL DEFAULT 100,
                    copied_count INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    last_run_at TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS saas_clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_user_id INTEGER NOT NULL,
                    client_name TEXT NOT NULL,
                    bot_token TEXT,
                    notes TEXT NOT NULL DEFAULT '',
                    plan_days INTEGER NOT NULL DEFAULT 30,
                    status TEXT NOT NULL DEFAULT 'draft',
                    expires_at TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            # Міграції для вже існуючих БД.
            self._ensure_column('autopost_profiles', 'last_sent_filename', 'TEXT')
            self._ensure_column('ai_jobs', 'provider', 'TEXT')
            self._ensure_column('ai_jobs', 'result_path', 'TEXT')
            self._ensure_column('ai_jobs', 'error_message', 'TEXT')
            self._ensure_column('ai_jobs', 'started_at', 'TEXT')
            self._ensure_column('ai_jobs', 'completed_at', 'TEXT')
            self._ensure_column('transfer_tasks', 'copied_count', 'INTEGER NOT NULL DEFAULT 0')
            self._ensure_column('transfer_tasks', 'last_error', 'TEXT')
            self._ensure_column('transfer_tasks', 'last_run_at', 'TEXT')
            self._ensure_column('saas_clients', 'bot_token', 'TEXT')
            self._ensure_column('saas_clients', 'notes', "TEXT NOT NULL DEFAULT ''")
            self._ensure_column('saas_clients', 'plan_days', 'INTEGER NOT NULL DEFAULT 30')
            self._ensure_column('saas_clients', 'expires_at', 'TEXT')

    def _ensure_column(self, table_name: str, column_name: str, ddl: str) -> None:
        cols = {row['name'] for row in self.connection.execute(f"PRAGMA table_info({table_name})").fetchall()}
        if column_name not in cols:
            self.connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl}")

    # --- Користувачі ---
    def upsert_user(self, user_id: int, nickname: str, role: str = 'user') -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO users (user_id, nickname, role)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET nickname = excluded.nickname
                """,
                (user_id, nickname, role),
            )

    def set_role(self, user_id: int, role: str) -> None:
        with self.connection:
            self.connection.execute("UPDATE users SET role = ? WHERE user_id = ?", (role, user_id))

    def get_role(self, user_id: int) -> str:
        row = self.connection.execute("SELECT role FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return str(row['role']) if row else 'user'

    # --- Автопостинг ---
    def create_autopost_profile(
        self,
        owner_user_id: int,
        name: str,
        channel_id: str,
        photo_folder: str,
        video_folder: str,
        publish_mode: str,
        interval_minutes: int,
        caption: str,
        enabled: bool = False,
    ) -> int:
        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO autopost_profiles (
                    owner_user_id, name, channel_id, photo_folder, video_folder,
                    publish_mode, interval_minutes, caption, enabled
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    owner_user_id,
                    name,
                    channel_id,
                    photo_folder,
                    video_folder,
                    publish_mode,
                    interval_minutes,
                    caption,
                    1 if enabled else 0,
                ),
            )
            return int(cursor.lastrowid)

    def list_autopost_profiles(self, owner_user_id: Optional[int] = None) -> list[AutopostProfile]:
        if owner_user_id is None:
            rows = self.connection.execute("SELECT * FROM autopost_profiles ORDER BY id").fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM autopost_profiles WHERE owner_user_id = ? ORDER BY id",
                (owner_user_id,),
            ).fetchall()
        return [self._row_to_profile(row) for row in rows]

    def get_autopost_profile(self, profile_id: int, owner_user_id: Optional[int] = None) -> Optional[AutopostProfile]:
        if owner_user_id is None:
            row = self.connection.execute("SELECT * FROM autopost_profiles WHERE id = ?", (profile_id,)).fetchone()
        else:
            row = self.connection.execute(
                "SELECT * FROM autopost_profiles WHERE id = ? AND owner_user_id = ?",
                (profile_id, owner_user_id),
            ).fetchone()
        return self._row_to_profile(row) if row else None

    def delete_autopost_profile(self, profile_id: int, owner_user_id: int) -> bool:
        with self.connection:
            cursor = self.connection.execute(
                "DELETE FROM autopost_profiles WHERE id = ? AND owner_user_id = ?",
                (profile_id, owner_user_id),
            )
        return cursor.rowcount > 0

    def toggle_autopost_profile(self, profile_id: int, owner_user_id: int) -> Optional[bool]:
        profile = self.get_autopost_profile(profile_id, owner_user_id)
        if profile is None:
            return None
        new_state = 0 if profile.enabled else 1
        with self.connection:
            self.connection.execute(
                "UPDATE autopost_profiles SET enabled = ? WHERE id = ? AND owner_user_id = ?",
                (new_state, profile_id, owner_user_id),
            )
        return bool(new_state)

    def touch_profile_sent(self, profile_id: int, post_type: str, filename: str | None = None) -> None:
        with self.connection:
            self.connection.execute(
                """
                UPDATE autopost_profiles
                SET last_post_type = ?, last_sent_at = CURRENT_TIMESTAMP, last_sent_filename = ?
                WHERE id = ?
                """,
                (post_type, filename, profile_id),
            )

    # --- AI ---
    def create_ai_job(self, user_id: int, job_type: str, prompt: str, provider: str | None = None) -> int:
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO ai_jobs (user_id, job_type, prompt, provider) VALUES (?, ?, ?, ?)",
                (user_id, job_type, prompt, provider),
            )
            return int(cursor.lastrowid)

    def get_ai_job(self, job_id: int, user_id: int | None = None) -> Optional[sqlite3.Row]:
        if user_id is None:
            row = self.connection.execute("SELECT * FROM ai_jobs WHERE id = ?", (job_id,)).fetchone()
        else:
            row = self.connection.execute(
                "SELECT * FROM ai_jobs WHERE id = ? AND user_id = ?",
                (job_id, user_id),
            ).fetchone()
        return row

    def list_ai_jobs(self, user_id: int) -> list[sqlite3.Row]:
        return list(
            self.connection.execute(
                "SELECT * FROM ai_jobs WHERE user_id = ? ORDER BY id DESC LIMIT 15",
                (user_id,),
            ).fetchall()
        )

    def mark_ai_job_running(self, job_id: int, provider: str) -> None:
        with self.connection:
            self.connection.execute(
                """
                UPDATE ai_jobs
                SET status = 'running', provider = ?, error_message = NULL, started_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (provider, job_id),
            )

    def mark_ai_job_done(self, job_id: int, result_path: str, provider: str) -> None:
        with self.connection:
            self.connection.execute(
                """
                UPDATE ai_jobs
                SET status = 'done', provider = ?, result_path = ?, error_message = NULL, completed_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (provider, result_path, job_id),
            )

    def mark_ai_job_failed(self, job_id: int, error_message: str, provider: str | None = None) -> None:
        with self.connection:
            self.connection.execute(
                """
                UPDATE ai_jobs
                SET status = 'failed', provider = COALESCE(?, provider), error_message = ?, completed_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (provider, error_message[:2000], job_id),
            )

    # --- Transfer ---
    def create_transfer_task(self, user_id: int, source_chat: str, target_chat: str, message_limit: int) -> int:
        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO transfer_tasks (user_id, source_chat, target_chat, message_limit)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, source_chat, target_chat, message_limit),
            )
            return int(cursor.lastrowid)

    def list_transfer_tasks(self, user_id: int) -> list[sqlite3.Row]:
        return list(
            self.connection.execute(
                "SELECT * FROM transfer_tasks WHERE user_id = ? ORDER BY id DESC LIMIT 25",
                (user_id,),
            ).fetchall()
        )

    def get_transfer_task(self, task_id: int, user_id: int | None = None) -> Optional[sqlite3.Row]:
        if user_id is None:
            row = self.connection.execute("SELECT * FROM transfer_tasks WHERE id = ?", (task_id,)).fetchone()
        else:
            row = self.connection.execute(
                "SELECT * FROM transfer_tasks WHERE id = ? AND user_id = ?",
                (task_id, user_id),
            ).fetchone()
        return row

    def update_transfer_task_status(self, task_id: int, status: str, error: str | None = None) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE transfer_tasks SET status = ?, last_error = ?, last_run_at = CURRENT_TIMESTAMP WHERE id = ?",
                (status, error, task_id),
            )

    def update_transfer_task_progress(self, task_id: int, copied_count: int, status: str = 'done') -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE transfer_tasks SET copied_count = ?, status = ?, last_error = NULL, last_run_at = CURRENT_TIMESTAMP WHERE id = ?",
                (copied_count, status, task_id),
            )

    # --- SaaS ---
    def create_saas_client(
        self,
        owner_user_id: int,
        client_name: str,
        bot_token: str = '',
        notes: str = '',
        plan_days: int = 30,
        status: str = 'draft',
    ) -> int:
        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO saas_clients (owner_user_id, client_name, bot_token, notes, plan_days, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (owner_user_id, client_name, bot_token, notes, plan_days, status),
            )
            return int(cursor.lastrowid)

    def list_saas_clients(self, owner_user_id: int) -> list[sqlite3.Row]:
        return list(
            self.connection.execute(
                "SELECT * FROM saas_clients WHERE owner_user_id = ? ORDER BY id DESC LIMIT 25",
                (owner_user_id,),
            ).fetchall()
        )

    def get_saas_client(self, client_id: int, owner_user_id: int | None = None) -> Optional[sqlite3.Row]:
        if owner_user_id is None:
            row = self.connection.execute("SELECT * FROM saas_clients WHERE id = ?", (client_id,)).fetchone()
        else:
            row = self.connection.execute(
                "SELECT * FROM saas_clients WHERE id = ? AND owner_user_id = ?",
                (client_id, owner_user_id),
            ).fetchone()
        return row

    def update_saas_client(
        self,
        client_id: int,
        owner_user_id: int,
        *,
        status: str | None = None,
        expires_at: str | None = None,
        bot_token: str | None = None,
        notes: str | None = None,
        plan_days: int | None = None,
    ) -> bool:
        client = self.get_saas_client(client_id, owner_user_id)
        if client is None:
            return False
        with self.connection:
            self.connection.execute(
                """
                UPDATE saas_clients
                SET status = COALESCE(?, status),
                    expires_at = COALESCE(?, expires_at),
                    bot_token = COALESCE(?, bot_token),
                    notes = COALESCE(?, notes),
                    plan_days = COALESCE(?, plan_days)
                WHERE id = ? AND owner_user_id = ?
                """,
                (status, expires_at, bot_token, notes, plan_days, client_id, owner_user_id),
            )
        return True

    @staticmethod
    def _row_to_profile(row: sqlite3.Row) -> AutopostProfile:
        return AutopostProfile(
            id=int(row['id']),
            owner_user_id=int(row['owner_user_id']),
            name=str(row['name']),
            channel_id=str(row['channel_id']),
            photo_folder=str(row['photo_folder']),
            video_folder=str(row['video_folder']),
            publish_mode=str(row['publish_mode']),
            interval_minutes=int(row['interval_minutes']),
            caption=str(row['caption']),
            enabled=bool(row['enabled']),
            last_post_type=str(row['last_post_type']),
            last_sent_at=row['last_sent_at'],
            last_sent_filename=row['last_sent_filename'],
        )
