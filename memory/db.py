import json
import os
import sqlite3
import uuid
from datetime import datetime
from typing import Any, Optional

from config import DB_PATH, DEFAULT_MODEL


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _get_conn() -> sqlite3.Connection:
    parent = os.path.dirname(DB_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    with _get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                model TEXT NOT NULL,
                last_interaction_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT UNIQUE NOT NULL,
                value TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'general',
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                meta TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                due_date TEXT NOT NULL DEFAULT '',
                priority TEXT NOT NULL DEFAULT 'medium',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                tags TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                run_at TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'all',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
        """)

        # Safe schema migrations for existing starter databases
        fact_cols = {r["name"] for r in conn.execute("PRAGMA table_info(facts)").fetchall()}
        if "category" not in fact_cols:
            conn.execute("ALTER TABLE facts ADD COLUMN category TEXT NOT NULL DEFAULT 'general'")

        msg_cols = {r["name"] for r in conn.execute("PRAGMA table_info(messages)").fetchall()}
        if "meta" not in msg_cols:
            conn.execute("ALTER TABLE messages ADD COLUMN meta TEXT")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)")
        conn.commit()


# --- Sessions ---

def ensure_session(session_id: Optional[str] = None, title: str = "שיחה חדשה", model: str = DEFAULT_MODEL) -> dict:
    sid = (session_id or "").strip() or str(uuid.uuid4())[:8]
    now = _now()
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        if row:
            return dict(row)
        conn.execute(
            """
            INSERT INTO sessions (id, title, model, last_interaction_id, created_at, updated_at)
            VALUES (?, ?, ?, NULL, ?, ?)
            """,
            (sid, title, model, now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        return dict(row)


def list_sessions(limit: int = 50) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.*,
                   (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
            FROM sessions s
            ORDER BY s.updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_session(session_id: str) -> Optional[dict]:
    with _get_conn() as conn:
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


def delete_session(session_id: str) -> bool:
    with _get_conn() as conn:
        conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Messages ---

def save_message(session_id: str, role: str, content: str, meta: Optional[dict] = None) -> int:
    ensure_session(session_id)
    now = _now()
    meta_str = json.dumps(meta, ensure_ascii=False) if meta else None
    with _get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO messages (session_id, role, content, meta, created_at) VALUES (?, ?, ?, ?, ?)",
            (session_id, role, content, meta_str, now),
        )
        conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
        conn.commit()
        return cur.lastrowid


def get_recent_messages(session_id: str, limit: int = 40) -> list[dict]:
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


# --- Facts (Long-Term Personal Memory) ---

def save_fact(key: str, value: str, category: str = "general") -> str:
    now = _now()
    clean_key = key.strip()
    clean_val = value.strip()
    clean_cat = (category or "general").strip().lower()
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO facts (key, value, category, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                category = excluded.category,
                updated_at = excluded.updated_at
            """,
            (clean_key, clean_val, clean_cat, now),
        )
        conn.commit()
    return f"Saved fact [{clean_cat}]: {clean_key} = {clean_val}"


def get_all_facts(category: Optional[str] = None) -> dict[str, str]:
    with _get_conn() as conn:
        if category:
            rows = conn.execute(
                "SELECT key, value FROM facts WHERE category = ? ORDER BY updated_at DESC",
                (category.strip().lower(),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT key, value FROM facts ORDER BY updated_at DESC").fetchall()
    return {row["key"]: row["value"] for row in rows}


def list_facts_detailed(category: Optional[str] = None) -> list[dict]:
    with _get_conn() as conn:
        if category:
            rows = conn.execute(
                "SELECT id, key, value, category, updated_at FROM facts WHERE category = ? ORDER BY updated_at DESC",
                (category.strip().lower(),),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, key, value, category, updated_at FROM facts ORDER BY category, updated_at DESC"
            ).fetchall()
    return [dict(r) for r in rows]


def delete_fact(key: str) -> str:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM facts WHERE key = ?", (key.strip(),))
        conn.commit()
    if cur.rowcount:
        return f"Deleted fact: {key}"
    return f"Fact not found: {key}"


# --- Tasks & Reminders ---

def add_task(title: str, due_date: str = "", priority: str = "medium", notes: str = "") -> dict:
    now = _now()
    prio = priority.strip().lower()
    if prio not in ("low", "medium", "high"):
        prio = "medium"
    with _get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO tasks (title, notes, due_date, priority, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'pending', ?, ?)
            """,
            (title.strip(), notes.strip(), due_date.strip(), prio, now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def list_tasks(status: Optional[str] = None) -> list[dict]:
    with _get_conn() as conn:
        if status and status in ("pending", "done"):
            rows = conn.execute(
                """
                SELECT * FROM tasks
                WHERE status = ?
                ORDER BY CASE priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, id DESC
                """,
                (status,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM tasks
                ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END,
                         CASE priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                         id DESC
                """
            ).fetchall()
    return [dict(r) for r in rows]


def update_task_status(task_id: int, status: str) -> Optional[dict]:
    st = "done" if status == "done" else "pending"
    with _get_conn() as conn:
        conn.execute(
            "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
            (st, _now(), task_id),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row) if row else None


def delete_task(task_id: int) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Personal Notes ---

def save_note(title: str, content: str, tags: str = "") -> dict:
    now = _now()
    with _get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO notes (title, content, tags, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (title.strip(), content.strip(), tags.strip(), now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def list_notes(query: Optional[str] = None, limit: int = 50) -> list[dict]:
    with _get_conn() as conn:
        if query and query.strip():
            like = f"%{query.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM notes
                WHERE title LIKE ? OR content LIKE ? OR tags LIKE ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (like, like, like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM notes ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def delete_note(note_id: int) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Reminders ---

def add_reminder(message: str, run_at: str, channel: str = "all") -> dict:
    now = _now()
    with _get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO reminders (message, run_at, channel, status, created_at)
            VALUES (?, ?, ?, 'pending', ?)
            """,
            (message.strip(), run_at.strip(), channel.strip() or "all", now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def list_reminders(status: Optional[str] = None) -> list[dict]:
    with _get_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE status = ? ORDER BY run_at ASC",
                (status,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM reminders ORDER BY run_at ASC").fetchall()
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


def delete_reminder(reminder_id: int) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Cross-Memory Search ---

def search_all_memory(query: str, limit: int = 10) -> dict:
    like = f"%{query.strip()}%"
    with _get_conn() as conn:
        facts = [
            dict(r)
            for r in conn.execute(
                "SELECT key, value, category, updated_at FROM facts WHERE key LIKE ? OR value LIKE ? LIMIT ?",
                (like, like, limit),
            ).fetchall()
        ]
        tasks = [
            dict(r)
            for r in conn.execute(
                "SELECT id, title, notes, due_date, priority, status FROM tasks WHERE title LIKE ? OR notes LIKE ? LIMIT ?",
                (like, like, limit),
            ).fetchall()
        ]
        notes = [
            dict(r)
            for r in conn.execute(
                "SELECT id, title, content, tags, updated_at FROM notes WHERE title LIKE ? OR content LIKE ? OR tags LIKE ? LIMIT ?",
                (like, like, like, limit),
            ).fetchall()
        ]
        messages = [
            dict(r)
            for r in conn.execute(
                "SELECT session_id, role, content, created_at FROM messages WHERE content LIKE ? ORDER BY id DESC LIMIT ?",
                (like, limit),
            ).fetchall()
        ]
    return {"facts": facts, "tasks": tasks, "notes": notes, "past_messages": messages}
