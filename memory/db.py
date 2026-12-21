import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Optional

from config import AGENT_NAME, DB_PATH, DEFAULT_MODEL, DEFAULT_THINKING_LEVEL

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


def is_postgres() -> bool:
    return bool(_database_url() and psycopg is not None)


class _CompatConn:
    """Unified thin wrapper supporting both PostgreSQL (DATABASE_URL) and SQLite."""

    def __init__(self, raw_conn: Any, pg: bool):
        self._conn = raw_conn
        self.pg = pg

    def _adapt(self, sql: str) -> str:
        if not self.pg:
            return sql
        return sql.replace("?", "%s")

    def execute(self, sql: str, params: tuple | list = ()) -> Any:
        q = self._adapt(sql)
        if self.pg:
            cur = self._conn.cursor()
            cur.execute(q, params)
            return cur
        return self._conn.execute(q, params)

    def insert_id(self, sql: str, params: tuple | list = ()) -> int:
        if self.pg:
            cur = self._conn.cursor()
            cur.execute(self._adapt(sql) + " RETURNING id", params)
            row = cur.fetchone()
            return int(row["id"])
        cur = self._conn.execute(sql, params)
        return int(cur.lastrowid)

    def commit(self) -> None:
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()


@contextmanager
def _get_conn():
    if is_postgres():
        raw = psycopg.connect(_database_url(), row_factory=dict_row)
        conn = _CompatConn(raw, pg=True)
    else:
        parent = os.path.dirname(DB_PATH)
        if parent:
            os.makedirs(parent, exist_ok=True)
        raw = sqlite3.connect(DB_PATH, check_same_thread=False)
        raw.row_factory = sqlite3.Row
        raw.execute("PRAGMA journal_mode=WAL;")
        raw.execute("PRAGMA foreign_keys=ON;")
        conn = _CompatConn(raw, pg=False)
    try:
        yield conn
    finally:
        conn.close()


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000)
    return f"{salt_hex}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, expected_hex = stored.split("$", 1)
        candidate = hash_password(password, salt=salt_hex).split("$", 1)[1]
        return hmac.compare_digest(candidate, expected_hex)
    except Exception:
        return False


def _ensure_column(conn: _CompatConn, table: str, column: str, definition: str) -> None:
    if conn.pg:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {definition}")
    else:
        cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    pk = "SERIAL PRIMARY KEY" if is_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with _get_conn() as conn:
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS users (
                id {pk},
                username TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                recovery_hash TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY,
                agent_name TEXT NOT NULL DEFAULT 'Jarvis',
                personality TEXT NOT NULL DEFAULT 'direct',
                custom_instructions TEXT NOT NULL DEFAULT '',
                default_model TEXT NOT NULL DEFAULT 'gemini-4-hydrogen',
                default_thinking TEXT NOT NULL DEFAULT 'medium',
                default_mode TEXT NOT NULL DEFAULT 'assistant',
                theme_mode TEXT NOT NULL DEFAULT 'dark',
                accent_theme TEXT NOT NULL DEFAULT 'ironman',
                avatar_hero TEXT NOT NULL DEFAULT 'jarvis',
                gemini_api_key TEXT NOT NULL DEFAULT '',
                anthropic_api_key TEXT NOT NULL DEFAULT '',
                openai_api_key TEXT NOT NULL DEFAULT '',
                daily_briefing_enabled INTEGER NOT NULL DEFAULT 0,
                daily_briefing_hour TEXT NOT NULL DEFAULT '08:00',
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL DEFAULT 1,
                title TEXT NOT NULL,
                model TEXT NOT NULL,
                last_interaction_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS facts (
                id {pk},
                user_id INTEGER NOT NULL DEFAULT 1,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'general',
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, key)
            )
        """)
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS messages (
                id {pk},
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                meta TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS tasks (
                id {pk},
                user_id INTEGER NOT NULL DEFAULT 1,
                title TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                due_date TEXT NOT NULL DEFAULT '',
                priority TEXT NOT NULL DEFAULT 'medium',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS notes (
                id {pk},
                user_id INTEGER NOT NULL DEFAULT 1,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                tags TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS reminders (
                id {pk},
                user_id INTEGER NOT NULL DEFAULT 1,
                message TEXT NOT NULL,
                run_at TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'all',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
        """)

        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS spaces (
                id {pk},
                user_id INTEGER NOT NULL DEFAULT 1,
                name TEXT NOT NULL,
                icon TEXT NOT NULL DEFAULT '✨',
                instructions TEXT NOT NULL DEFAULT '',
                session_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS ideas (
                id {pk},
                user_id INTEGER NOT NULL DEFAULT 1,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT 'general',
                created_at TEXT NOT NULL
            )
        """)
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS feed_items (
                id {pk},
                user_id INTEGER NOT NULL DEFAULT 1,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                topic TEXT NOT NULL DEFAULT 'כללי',
                prompt TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)

        # Safe migrations
        _ensure_column(conn, "users", "recovery_hash", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "user_settings", "avatar_hero", "TEXT NOT NULL DEFAULT 'jarvis'")
        _ensure_column(conn, "user_settings", "feed_prompt", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "sessions", "user_id", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "facts", "category", "TEXT NOT NULL DEFAULT 'general'")
        _ensure_column(conn, "facts", "user_id", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "messages", "meta", "TEXT")
        _ensure_column(conn, "tasks", "user_id", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "notes", "user_id", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "reminders", "user_id", "INTEGER NOT NULL DEFAULT 1")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, updated_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks(user_id, status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_facts_user ON facts(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_spaces_user ON spaces(user_id, updated_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ideas_user ON ideas(user_id, id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_feed_user ON feed_items(user_id, id)")
        conn.commit()


# --- Users & Settings ---

def create_user(username: str, password: str, display_name: str = "", recovery_word: str = "") -> dict:
    uname = username.strip().lower()
    if len(uname) < 2:
        raise ValueError("שם משתמש חייב להכיל לפחות 2 תווים")
    if len(password) < 4:
        raise ValueError("סיסמה חייבת להכיל לפחות 4 תווים")
    dname = (display_name or username).strip()
    now = _now()
    pw_hash = hash_password(password)
    rec_clean = (recovery_word or "").strip().lower()
    rec_hash = hash_password(rec_clean) if rec_clean else ""
    with _get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE username = ?", (uname,)).fetchone()
        if existing:
            raise ValueError("שם המשתמש כבר תפוס")
        uid = conn.insert_id(
            "INSERT INTO users (username, display_name, password_hash, recovery_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (uname, dname, pw_hash, rec_hash, now),
        )
        conn.execute(
            """
            INSERT INTO user_settings (user_id, agent_name, default_model, default_thinking, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (uid, AGENT_NAME, DEFAULT_MODEL, DEFAULT_THINKING_LEVEL, now),
        )
        conn.commit()
        return {"id": uid, "username": uname, "display_name": dname, "created_at": now}


def change_user_password(user_id: int, current_password: str, new_password: str, recovery_word: Optional[str] = None) -> None:
    if len(new_password) < 4:
        raise ValueError("הסיסמה החדשה חייבת להכיל לפחות 4 תווים")
    with _get_conn() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row or not verify_password(current_password, row["password_hash"]):
            raise ValueError("הסיסמה הנוכחית שגויה")
        new_hash = hash_password(new_password)
        if recovery_word is not None and recovery_word.strip():
            rec_hash = hash_password(recovery_word.strip().lower())
            conn.execute("UPDATE users SET password_hash = ?, recovery_hash = ? WHERE id = ?", (new_hash, rec_hash, user_id))
        else:
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, user_id))
        conn.commit()


def reset_password_with_recovery(username: str, recovery_word: str, new_password: str) -> dict:
    uname = username.strip().lower()
    rec = (recovery_word or "").strip().lower()
    if len(new_password) < 4:
        raise ValueError("הסיסמה החדשה חייבת להכיל לפחות 4 תווים")
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (uname,)).fetchone()
        if not row:
            raise ValueError("משתמש לא נמצא")
        stored_rec = row["recovery_hash"] or ""
        if not stored_rec:
            raise ValueError("לא הוגדרה מילת שחזור לחשבון זה. ניתן לשנות סיסמה מתוך האזור האישי או ליצור חשבון חדש.")
        if not verify_password(rec, stored_rec):
            raise ValueError("מילת השחזור שגויה")
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), row["id"]))
        conn.commit()
        return {
            "id": row["id"],
            "username": row["username"],
            "display_name": row["display_name"],
            "created_at": row["created_at"],
        }


def authenticate_user(username: str, password: str) -> Optional[dict]:
    uname = username.strip().lower()
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (uname,)).fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            return None
        return {
            "id": row["id"],
            "username": row["username"],
            "display_name": row["display_name"],
            "created_at": row["created_at"],
        }


def get_user_by_id(user_id: int) -> Optional[dict]:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT id, username, display_name, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None


def get_user_settings(user_id: int) -> dict:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
        if row:
            return dict(row)
        now = _now()
        conn.execute(
            """
            INSERT INTO user_settings (user_id, agent_name, default_model, default_thinking, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO NOTHING
            """,
            (user_id, AGENT_NAME, DEFAULT_MODEL, DEFAULT_THINKING_LEVEL, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row)


def update_user_settings(user_id: int, updates: dict[str, Any]) -> dict:
    get_user_settings(user_id)
    allowed = {
        "agent_name",
        "personality",
        "custom_instructions",
        "default_model",
        "default_thinking",
        "default_mode",
        "theme_mode",
        "accent_theme",
        "avatar_hero",
        "feed_prompt",
        "gemini_api_key",
        "anthropic_api_key",
        "openai_api_key",
        "daily_briefing_enabled",
        "daily_briefing_hour",
    }
    fields = ["updated_at = ?"]
    params: list[Any] = [_now()]
    for k, v in updates.items():
        if k in allowed and v is not None:
            fields.append(f"{k} = ?")
            params.append(v)
    params.append(user_id)
    with _get_conn() as conn:
        conn.execute(f"UPDATE user_settings SET {', '.join(fields)} WHERE user_id = ?", params)
        conn.commit()
    return get_user_settings(user_id)


def get_user_stats(user_id: int) -> dict:
    with _get_conn() as conn:
        sessions = conn.execute("SELECT COUNT(*) AS c FROM sessions WHERE user_id = ?", (user_id,)).fetchone()["c"]
        messages = conn.execute(
            "SELECT COUNT(*) AS c FROM messages m JOIN sessions s ON s.id = m.session_id WHERE s.user_id = ?",
            (user_id,),
        ).fetchone()["c"]
        facts = conn.execute("SELECT COUNT(*) AS c FROM facts WHERE user_id = ?", (user_id,)).fetchone()["c"]
        tasks_done = conn.execute(
            "SELECT COUNT(*) AS c FROM tasks WHERE user_id = ? AND status = 'done'", (user_id,)
        ).fetchone()["c"]
        tasks_pending = conn.execute(
            "SELECT COUNT(*) AS c FROM tasks WHERE user_id = ? AND status = 'pending'", (user_id,)
        ).fetchone()["c"]
        notes = conn.execute("SELECT COUNT(*) AS c FROM notes WHERE user_id = ?", (user_id,)).fetchone()["c"]
    return {
        "sessions": int(sessions),
        "messages": int(messages),
        "facts": int(facts),
        "tasks_done": int(tasks_done),
        "tasks_pending": int(tasks_pending),
        "notes": int(notes),
    }


# --- Sessions ---

def ensure_session(
    session_id: Optional[str] = None,
    title: str = "שיחה חדשה",
    model: str = DEFAULT_MODEL,
    user_id: int = 1,
) -> dict:
    sid = (session_id or "").strip() or str(uuid.uuid4())[:8]
    now = _now()
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        if row:
            return dict(row)
        conn.execute(
            """
            INSERT INTO sessions (id, user_id, title, model, last_interaction_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, NULL, ?, ?)
            """,
            (sid, user_id, title, model, now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        return dict(row)


def list_sessions(user_id: int = 1, limit: int = 50) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.*,
                   (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
            FROM sessions s
            WHERE s.user_id = ?
            ORDER BY s.updated_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def get_session(session_id: str, user_id: Optional[int] = None) -> Optional[dict]:
    with _get_conn() as conn:
        if user_id is not None:
            row = conn.execute("SELECT * FROM sessions WHERE id = ? AND user_id = ?", (session_id, user_id)).fetchone()
        else:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return dict(row) if row else None


def update_session(
    session_id: str,
    *,
    title: Optional[str] = None,
    model: Optional[str] = None,
    last_interaction_id: Optional[str] = None,
    clear_interaction: bool = False,
) -> None:
    fields = ["updated_at = ?"]
    params: list[Any] = [_now()]
    if title is not None:
        fields.append("title = ?")
        params.append(title.strip()[:80] or "שיחה חדשה")
    if model is not None:
        fields.append("model = ?")
        params.append(model)
    if clear_interaction:
        fields.append("last_interaction_id = NULL")
    elif last_interaction_id is not None:
        fields.append("last_interaction_id = ?")
        params.append(last_interaction_id)
    params.append(session_id)
    with _get_conn() as conn:
        conn.execute(f"UPDATE sessions SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()


def delete_session(session_id: str, user_id: Optional[int] = None) -> bool:
    with _get_conn() as conn:
        if user_id is not None:
            row = conn.execute("SELECT id FROM sessions WHERE id = ? AND user_id = ?", (session_id, user_id)).fetchone()
            if not row:
                return False
        conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Messages ---

def save_message(session_id: str, role: str, content: str, meta: Optional[dict] = None, user_id: int = 1) -> int:
    ensure_session(session_id, user_id=user_id)
    now = _now()
    meta_str = json.dumps(meta, ensure_ascii=False) if meta else None
    with _get_conn() as conn:
        mid = conn.insert_id(
            "INSERT INTO messages (session_id, role, content, meta, created_at) VALUES (?, ?, ?, ?, ?)",
            (session_id, role, content, meta_str, now),
        )
        conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
        conn.commit()
        return mid


def get_recent_messages(session_id: str, limit: int = 100) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, role, content, meta, created_at
            FROM messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, limit),
        ).fetchall()
    result = []
    for row in reversed(rows):
        item = dict(row)
        if item.get("meta"):
            try:
                item["meta"] = json.loads(item["meta"])
            except Exception:
                item["meta"] = None
        result.append(item)
    return result


def delete_message(message_id: int, user_id: int) -> bool:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT m.id FROM messages m JOIN sessions s ON s.id = m.session_id WHERE m.id = ? AND s.user_id = ?",
            (message_id, user_id),
        ).fetchone()
        if not row:
            return False
        cur = conn.execute("DELETE FROM messages WHERE id = ?", (message_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Facts ---

def save_fact(key: str, value: str, category: str = "general", user_id: int = 1) -> str:
    now = _now()
    clean_key = key.strip()
    clean_val = value.strip()
    clean_cat = (category or "general").strip().lower()
    with _get_conn() as conn:
        existing = conn.execute("SELECT id FROM facts WHERE user_id = ? AND key = ?", (user_id, clean_key)).fetchone()
        if existing:
            conn.execute(
                "UPDATE facts SET value = ?, category = ?, updated_at = ? WHERE id = ?",
                (clean_val, clean_cat, now, existing["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO facts (user_id, key, value, category, updated_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, clean_key, clean_val, clean_cat, now),
            )
        conn.commit()
    return f"Saved fact [{clean_cat}]: {clean_key} = {clean_val}"


def get_all_facts(category: Optional[str] = None, user_id: int = 1) -> dict[str, str]:
    with _get_conn() as conn:
        if category:
            rows = conn.execute(
                "SELECT key, value FROM facts WHERE user_id = ? AND category = ? ORDER BY updated_at DESC",
                (user_id, category.strip().lower()),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT key, value FROM facts WHERE user_id = ? ORDER BY updated_at DESC", (user_id,)
            ).fetchall()
    return {row["key"]: row["value"] for row in rows}


def list_facts_detailed(category: Optional[str] = None, user_id: int = 1) -> list[dict]:
    with _get_conn() as conn:
        if category:
            rows = conn.execute(
                "SELECT id, key, value, category, updated_at FROM facts WHERE user_id = ? AND category = ? ORDER BY updated_at DESC",
                (user_id, category.strip().lower()),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, key, value, category, updated_at FROM facts WHERE user_id = ? ORDER BY category, updated_at DESC",
                (user_id,),
            ).fetchall()
    return [dict(r) for r in rows]


def delete_fact(key: str, user_id: int = 1) -> str:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM facts WHERE user_id = ? AND key = ?", (user_id, key.strip()))
        conn.commit()
    return f"Deleted fact: {key}" if cur.rowcount else f"Fact not found: {key}"


def clear_all_facts(user_id: int = 1) -> int:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM facts WHERE user_id = ?", (user_id,))
        conn.commit()
        return cur.rowcount


# --- Tasks ---

def add_task(title: str, due_date: str = "", priority: str = "medium", notes: str = "", user_id: int = 1) -> dict:
    now = _now()
    prio = priority.strip().lower()
    if prio not in ("low", "medium", "high"):
        prio = "medium"
    with _get_conn() as conn:
        tid = conn.insert_id(
            """
            INSERT INTO tasks (user_id, title, notes, due_date, priority, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (user_id, title.strip(), notes.strip(), due_date.strip(), prio, now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        return dict(row)


def list_tasks(status: Optional[str] = None, user_id: int = 1) -> list[dict]:
    with _get_conn() as conn:
        if status and status in ("pending", "done"):
            rows = conn.execute(
                """
                SELECT * FROM tasks
                WHERE user_id = ? AND status = ?
                ORDER BY CASE priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, id DESC
                """,
                (user_id, status),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM tasks
                WHERE user_id = ?
                ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END,
                         CASE priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                         id DESC
                """,
                (user_id,),
            ).fetchall()
    return [dict(r) for r in rows]


def update_task_status(task_id: int, status: str, user_id: Optional[int] = None) -> Optional[dict]:
    st = "done" if status == "done" else "pending"
    with _get_conn() as conn:
        if user_id is not None:
            conn.execute(
                "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (st, _now(), task_id, user_id),
            )
        else:
            conn.execute("UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?", (st, _now(), task_id))
        conn.commit()
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row) if row else None


def delete_task(task_id: int, user_id: Optional[int] = None) -> bool:
    with _get_conn() as conn:
        if user_id is not None:
            cur = conn.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
        else:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Notes ---

def save_note(title: str, content: str, tags: str = "", user_id: int = 1) -> dict:
    now = _now()
    with _get_conn() as conn:
        nid = conn.insert_id(
            """
            INSERT INTO notes (user_id, title, content, tags, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, title.strip(), content.strip(), tags.strip(), now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (nid,)).fetchone()
        return dict(row)


def list_notes(query: Optional[str] = None, limit: int = 50, user_id: int = 1) -> list[dict]:
    with _get_conn() as conn:
        if query and query.strip():
            like = f"%{query.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM notes
                WHERE user_id = ? AND (title LIKE ? OR content LIKE ? OR tags LIKE ?)
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (user_id, like, like, like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM notes WHERE user_id = ? ORDER BY updated_at DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
    return [dict(r) for r in rows]


def delete_note(note_id: int, user_id: Optional[int] = None) -> bool:
    with _get_conn() as conn:
        if user_id is not None:
            cur = conn.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
        else:
            cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Reminders ---

def add_reminder(message: str, run_at: str, channel: str = "all", user_id: int = 1) -> dict:
    now = _now()
    with _get_conn() as conn:
        rid = conn.insert_id(
            """
            INSERT INTO reminders (user_id, message, run_at, channel, status, created_at)
            VALUES (?, ?, ?, ?, 'pending', ?)
            """,
            (user_id, message.strip(), run_at.strip(), channel.strip() or "all", now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (rid,)).fetchone()
        return dict(row)


def list_reminders(status: Optional[str] = None, user_id: int = 1) -> list[dict]:
    with _get_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE user_id = ? AND status = ? ORDER BY run_at ASC",
                (user_id, status),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE user_id = ? ORDER BY run_at ASC", (user_id,)
            ).fetchall()
    return [dict(r) for r in rows]


def get_due_reminders() -> list[dict]:
    now = _now()
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM reminders WHERE status = 'pending' AND run_at <= ? ORDER BY run_at ASC",
            (now,),
        ).fetchall()
    return [dict(r) for r in rows]


def mark_reminder_sent(reminder_id: int) -> None:
    with _get_conn() as conn:
        conn.execute("UPDATE reminders SET status = 'sent' WHERE id = ?", (reminder_id,))
        conn.commit()


def delete_reminder(reminder_id: int, user_id: Optional[int] = None) -> bool:
    with _get_conn() as conn:
        if user_id is not None:
            cur = conn.execute("DELETE FROM reminders WHERE id = ? AND user_id = ?", (reminder_id, user_id))
        else:
            cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Cross-Memory Search ---

def search_all_memory(query: str, limit: int = 10, user_id: int = 1) -> dict:
    like = f"%{query.strip()}%"
    with _get_conn() as conn:
        facts = [
            dict(r)
            for r in conn.execute(
                "SELECT key, value, category, updated_at FROM facts WHERE user_id = ? AND (key LIKE ? OR value LIKE ?) LIMIT ?",
                (user_id, like, like, limit),
            ).fetchall()
        ]
        tasks = [
            dict(r)
            for r in conn.execute(
                "SELECT id, title, notes, due_date, priority, status FROM tasks WHERE user_id = ? AND (title LIKE ? OR notes LIKE ?) LIMIT ?",
                (user_id, like, like, limit),
            ).fetchall()
        ]
        notes = [
            dict(r)
            for r in conn.execute(
                "SELECT id, title, content, tags, updated_at FROM notes WHERE user_id = ? AND (title LIKE ? OR content LIKE ? OR tags LIKE ?) LIMIT ?",
                (user_id, like, like, like, limit),
            ).fetchall()
        ]
        messages = [
            dict(r)
            for r in conn.execute(
                """
                SELECT m.session_id, m.role, m.content, m.created_at
                FROM messages m
                JOIN sessions s ON s.id = m.session_id
                WHERE s.user_id = ? AND m.content LIKE ?
                ORDER BY m.id DESC LIMIT ?
                """,
                (user_id, like, limit),
            ).fetchall()
        ]
    return {"facts": facts, "tasks": tasks, "notes": notes, "past_messages": messages}


# --- Spaces ---

def list_spaces(user_id: int = 1) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM spaces WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_space(name: str, icon: str = "✨", instructions: str = "", user_id: int = 1) -> dict:
    now = _now()
    sess = ensure_session(None, title=name.strip() or "מרחב חדש", user_id=user_id)
    with _get_conn() as conn:
        sid = conn.insert_id(
            """
            INSERT INTO spaces (user_id, name, icon, instructions, session_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, name.strip(), (icon or "✨").strip()[:8], instructions.strip(), sess["id"], now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM spaces WHERE id = ?", (sid,)).fetchone()
        return dict(row)


def delete_space(space_id: int, user_id: int = 1) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM spaces WHERE id = ? AND user_id = ?", (space_id, user_id))
        conn.commit()
        return cur.rowcount > 0


# --- Ideas ---

def list_ideas(user_id: int = 1) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM ideas WHERE user_id = ? ORDER BY id DESC LIMIT 100",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_idea(title: str, description: str = "", category: str = "general", user_id: int = 1) -> dict:
    now = _now()
    with _get_conn() as conn:
        iid = conn.insert_id(
            "INSERT INTO ideas (user_id, title, description, category, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, title.strip(), description.strip(), (category or "general").strip(), now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (iid,)).fetchone()
        return dict(row)


def delete_idea(idea_id: int, user_id: int = 1) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM ideas WHERE id = ? AND user_id = ?", (idea_id, user_id))
        conn.commit()
        return cur.rowcount > 0


# --- Feed Items ---

def list_feed_items(user_id: int = 1) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM feed_items WHERE user_id = ? ORDER BY id DESC LIMIT 60",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_feed_item(title: str, summary: str, topic: str = "כללי", prompt: str = "", user_id: int = 1) -> dict:
    now = _now()
    with _get_conn() as conn:
        fid = conn.insert_id(
            "INSERT INTO feed_items (user_id, title, summary, topic, prompt, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, title.strip(), summary.strip(), (topic or "כללי").strip(), prompt.strip(), now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM feed_items WHERE id = ?", (fid,)).fetchone()
        return dict(row)


def delete_feed_item(item_id: int, user_id: int = 1) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM feed_items WHERE id = ? AND user_id = ?", (item_id, user_id))
        conn.commit()
        return cur.rowcount > 0

