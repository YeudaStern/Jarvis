import ast
import math
import operator
import os
import re
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
from typing import Any

import httpx

from config import WORKSPACE_DIR
from memory.db import (
    add_reminder as db_add_reminder,
    add_task as db_add_task,
    delete_fact as db_delete_fact,
    delete_note as db_delete_note,
    delete_task as db_delete_task,
    list_facts_detailed,
    list_notes as db_list_notes,
    list_reminders as db_list_reminders,
    list_tasks as db_list_tasks,
    save_fact as db_save_fact,
    save_note as db_save_note,
    search_all_memory,
    update_task_status,
)

# --- Memory Tools ---

def remember_fact(key: str, value: str, category: str = "general") -> dict:
    msg = db_save_fact(key, value, category=category)
    return {"status": "ok", "message": msg, "key": key, "value": value, "category": category}


def recall_facts(category: str = "") -> dict:
    facts = list_facts_detailed(category=category or None)
    return {"count": len(facts), "facts": facts}


def forget_fact(key: str) -> dict:
    msg = db_delete_fact(key)
    return {"status": "ok", "message": msg}


def search_memory(query: str) -> dict:
    return search_all_memory(query)


# --- Task Tools ---

def add_task(title: str, due_date: str = "", priority: str = "medium", notes: str = "") -> dict:
    task = db_add_task(title=title, due_date=due_date, priority=priority, notes=notes)
    return {"status": "ok", "task": task}


def list_tasks(status: str = "pending") -> dict:
    st = None if status == "all" else status
    tasks = db_list_tasks(status=st)
    return {"count": len(tasks), "tasks": tasks}


def complete_task(task_id: int) -> dict:
    task = update_task_status(int(task_id), "done")
    if not task:
        return {"status": "error", "message": f"Task #{task_id} not found"}
    return {"status": "ok", "task": task}


def delete_task(task_id: int) -> dict:
    ok = db_delete_task(int(task_id))
    return {"status": "ok" if ok else "not_found", "task_id": int(task_id)}


# --- Note Tools ---

def save_note(title: str, content: str, tags: str = "") -> dict:
    note = db_save_note(title=title, content=content, tags=tags)
    return {"status": "ok", "note": note}


def search_notes(query: str = "") -> dict:
    notes = db_list_notes(query=query or None)
    return {"count": len(notes), "notes": notes}


def delete_note(note_id: int) -> dict:
    ok = db_delete_note(int(note_id))
    return {"status": "ok" if ok else "not_found", "note_id": int(note_id)}


# --- Reminder Tools ---

def schedule_reminder(message: str, minutes_from_now: int = 0, run_at: str = "") -> dict:
    if run_at and run_at.strip():
        target_iso = run_at.strip()
    elif minutes_from_now and int(minutes_from_now) > 0:
        target_iso = (datetime.now() + timedelta(minutes=int(minutes_from_now))).isoformat(timespec="seconds")
    else:
        return {"error": "Provide either minutes_from_now (> 0) or run_at (YYYY-MM-DDTHH:MM:SS)"}
    rem = db_add_reminder(message=message, run_at=target_iso)
    return {"status": "ok", "reminder": rem}


def list_reminders(status: str = "pending") -> dict:
    st = None if status == "all" else status
    rems = db_list_reminders(status=st)
    return {"count": len(rems), "reminders": rems}


# --- Utility Tools ---

def get_current_datetime() -> dict:
    now = datetime.now().astimezone()
    days_he = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]
    return {
        "iso": now.isoformat(timespec="seconds"),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "weekday": now.strftime("%A"),
        "weekday_he": f"יום {days_he[now.weekday()]}",
        "timezone": str(now.tzinfo),
    }


_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "pow": pow,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "ceil": math.ceil,
    "floor": math.floor,
    "factorial": math.factorial,
}

_SAFE_NAMES = {"pi": math.pi, "e": math.e, "tau": math.tau}


def _eval_node(node: ast.AST) -> Any:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id in _SAFE_NAMES:
        return _SAFE_NAMES[node.id]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponent too large")
        return _SAFE_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS:
        args = [_eval_node(a) for a in node.args]
        return _SAFE_FUNCS[node.func.id](*args)
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def calculate(expression: str) -> dict:
    try:
        expr = expression.replace("^", "**").strip()
        tree = ast.parse(expr, mode="eval")
        value = _eval_node(tree.body)
        return {"expression": expression, "result": value}
    except Exception as e:
        return {"expression": expression, "error": str(e)}


from urllib.parse import parse_qs, unquote, urlparse


def _clean_ddg_url(href: str) -> str:
    if "uddg=" in href:
        qs = parse_qs(urlparse(href).query)
        if "uddg" in qs and qs["uddg"]:
            return unquote(qs["uddg"][0])
    return href


def web_search(query: str, max_results: int = 5) -> dict:
    """Free live web search via DuckDuckGo HTML with Lite fallback."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7",
    }
    results = []
    try:
        with httpx.Client(follow_redirects=True, timeout=15.0, headers=headers) as client:
            resp = client.post("https://html.duckduckgo.com/html/", data={"q": query})
            if resp.status_code == 200:
                blocks = re.findall(
                    r'(?is)<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
                    r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
                    resp.text,
                )
                for href, title_html, snip_html in blocks[:max_results]:
                    title = unescape(re.sub(r"<[^>]+>", "", title_html)).strip()
                    snippet = unescape(re.sub(r"<[^>]+>", "", snip_html)).strip()
                    results.append({"title": title, "url": _clean_ddg_url(href), "snippet": snippet})

            # Fallback to DDG Lite if HTML returned nothing
            if not results:
                resp2 = client.post("https://lite.duckduckgo.com/lite/", data={"q": query})
                if resp2.status_code == 200:
                    links = re.findall(r'(?is)<a[^>]+class="result-link"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', resp2.text)
                    snips = re.findall(r'(?is)<td[^>]+class="result-snippet"[^>]*>(.*?)</td>', resp2.text)
                    for i, (href, title_html) in enumerate(links[:max_results]):
                        title = unescape(re.sub(r"<[^>]+>", "", title_html)).strip()
                        snippet = unescape(re.sub(r"<[^>]+>", "", snips[i])).strip() if i < len(snips) else ""
                        results.append({"title": title, "url": _clean_ddg_url(href), "snippet": snippet})

            # Fallback 2: Bing RSS (very reliable, clean XML, no CAPTCHA)
            if not results:
                resp3 = client.get("https://www.bing.com/search", params={"q": query, "format": "rss"})
                if resp3.status_code == 200 and "<item>" in resp3.text:
                    items = re.findall(
                        r"(?is)<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>.*?<description>(.*?)</description>.*?</item>",
                        resp3.text,
                    )
                    for title_raw, link_raw, desc_raw in items[:max_results]:
                        title = unescape(re.sub(r"<[^>]+>", "", title_raw)).strip()
                        snippet = unescape(re.sub(r"<[^>]+>", "", desc_raw)).strip()
                        results.append({"title": title, "url": unescape(link_raw).strip(), "snippet": snippet})

        return {"query": query, "count": len(results), "results": results}
    except Exception as e:
        return {"query": query, "error": str(e), "results": []}


def fetch_webpage(url: str, max_chars: int = 8000) -> dict:
    if not url.startswith(("http://", "https://")):
        return {"error": "URL must start with http:// or https://"}
    try:
        with httpx.Client(follow_redirects=True, timeout=15.0, headers={"User-Agent": "NovaPersonalAgent/1.0"}) as client:
            resp = client.get(url)
            resp.raise_for_status()
            html = resp.text
        # Strip scripts/styles and HTML tags
        cleaned = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", html)
        cleaned = re.sub(r"(?s)<[^>]+>", " ", cleaned)
        cleaned = unescape(re.sub(r"\s+", " ", cleaned)).strip()
        return {
            "url": str(resp.url),
            "status_code": resp.status_code,
            "content": cleaned[:max_chars],
            "truncated": len(cleaned) > max_chars,
        }
    except Exception as e:
        return {"url": url, "error": str(e)}


# --- Sandboxed Workspace File Tools ---

def _safe_workspace_path(filename: str) -> Path:
    root = Path(WORKSPACE_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = (root / filename).resolve()
    if root != target and root not in target.parents:
        raise ValueError("Access denied: path escapes workspace directory")
    return target


def list_workspace_files() -> dict:
    root = Path(WORKSPACE_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    files = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            files.append({
                "path": str(p.relative_to(root)).replace("\\", "/"),
                "size_bytes": p.stat().st_size,
            })
    return {"workspace": str(root), "count": len(files), "files": files}


def read_workspace_file(filename: str, max_chars: int = 12000) -> dict:
    try:
        path = _safe_workspace_path(filename)
        if not path.exists() or not path.is_file():
            return {"error": f"File not found: {filename}"}
        text = path.read_text(encoding="utf-8", errors="replace")
        return {
            "filename": filename,
            "content": text[:max_chars],
            "truncated": len(text) > max_chars,
        }
    except Exception as e:
        return {"error": str(e)}


def write_workspace_file(filename: str, content: str) -> dict:
    try:
        path = _safe_workspace_path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {
            "status": "ok",
            "filename": filename,
            "size_bytes": path.stat().st_size,
        }
    except Exception as e:
        return {"error": str(e)}


# --- Website Builder Tools ---

def _sanitize_slug(slug: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "-", (slug or "").strip().lower()).strip("-")
    return clean or f"site-{datetime.now().strftime('%H%M%S')}"


def create_website(slug: str, title: str, html_code: str) -> dict:
    """Create or update a full designed HTML/CSS/JS website hosted live at /sites/<slug>."""
    safe_slug = _sanitize_slug(slug)
    rel_path = f"sites/{safe_slug}/index.html"
    try:
        path = _safe_workspace_path(rel_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html_code, encoding="utf-8")
        return {
            "status": "ok",
            "slug": safe_slug,
            "title": title,
            "url": f"/sites/{safe_slug}",
            "size_bytes": path.stat().st_size,
            "message": f"Website '{title}' published live at /sites/{safe_slug}",
        }
    except Exception as e:
        return {"error": str(e)}


def list_websites() -> dict:
    """List all websites created by the agent."""
    try:
        sites_root = _safe_workspace_path("sites")
        sites_root.mkdir(parents=True, exist_ok=True)
        sites = []
        for d in sorted(sites_root.iterdir()):
            idx = d / "index.html"
            if d.is_dir() and idx.exists():
                sites.append({
                    "slug": d.name,
                    "url": f"/sites/{d.name}",
                    "size_bytes": idx.stat().st_size,
                })
        return {"count": len(sites), "sites": sites}
    except Exception as e:
        return {"error": str(e)}


# --- Registry ---

TOOL_FUNCTIONS = {
    "remember_fact": remember_fact,
    "recall_facts": recall_facts,
    "forget_fact": forget_fact,
    "search_memory": search_memory,
    "add_task": add_task,
    "list_tasks": list_tasks,
    "complete_task": complete_task,
    "delete_task": delete_task,
    "save_note": save_note,
    "search_notes": search_notes,
    "delete_note": delete_note,
    "schedule_reminder": schedule_reminder,
    "list_reminders": list_reminders,
    "get_current_datetime": get_current_datetime,
    "calculate": calculate,
    "web_search": web_search,
    "fetch_webpage": fetch_webpage,
    "list_workspace_files": list_workspace_files,
    "read_workspace_file": read_workspace_file,
    "write_workspace_file": write_workspace_file,
    "create_website": create_website,
    "list_websites": list_websites,
}

# Interactions API tool declarations (JSON Schema lowercase types)
CUSTOM_TOOL_DECLARATIONS = [
    {
        "type": "function",
        "name": "remember_fact",
        "description": "Save a persistent personal fact, preference, goal, or detail about the user into long-term memory.",
        "parameters": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "description": "Short unique label for the fact, e.g. 'name', 'study_major', 'favorite_language'"},
                "value": {"type": "string", "description": "The information to remember"},
                "category": {
                    "type": "string",
                    "description": "Category: profile, preference, work, goal, relationship, or general",
                },
            },
            "required": ["key", "value"],
        },
    },
    {
        "type": "function",
        "name": "recall_facts",
        "description": "Retrieve all stored personal facts from long-term memory, optionally filtered by category.",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "Optional category filter"},
            },
        },
    },
    {
        "type": "function",
        "name": "forget_fact",
        "description": "Delete a stored fact from long-term memory by key.",
        "parameters": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "description": "Exact key of the fact to remove"},
            },
            "required": ["key"],
        },
    },
    {
        "type": "function",
        "name": "search_memory",
        "description": "Search across all stored facts, tasks, notes, and past conversation messages for a keyword or topic.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keyword or phrase to search for"},
            },
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "add_task",
        "description": "Add a personal task, to-do item, or reminder for the user.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Clear, concise task title"},
                "due_date": {"type": "string", "description": "Optional due date or time (e.g. '2026-12-25' or 'מחר 10:00')"},
                "priority": {"type": "string", "description": "Priority: low, medium, or high"},
                "notes": {"type": "string", "description": "Optional extra details"},
            },
            "required": ["title"],
        },
    },
    {
        "type": "function",
        "name": "list_tasks",
        "description": "List the user's personal tasks.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Filter by 'pending', 'done', or 'all' (default 'pending')"},
            },
        },
    },
    {
        "type": "function",
        "name": "complete_task",
        "description": "Mark a task as completed by its numeric ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "task_id": {"type": "integer", "description": "The numeric ID of the task"},
            },
            "required": ["task_id"],
        },
    },
    {
        "type": "function",
        "name": "delete_task",
        "description": "Permanently delete a task by its numeric ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "task_id": {"type": "integer", "description": "The numeric ID of the task"},
            },
            "required": ["task_id"],
        },
    },
    {
        "type": "function",
        "name": "save_note",
        "description": "Save a personal note, idea, summary, or draft into the user's notebook.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Short title for the note"},
                "content": {"type": "string", "description": "Full text content of the note"},
                "tags": {"type": "string", "description": "Optional comma-separated tags"},
            },
            "required": ["title", "content"],
        },
    },
    {
        "type": "function",
        "name": "search_notes",
        "description": "List or search saved personal notes by keyword.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional keyword to filter notes"},
            },
        },
    },
    {
        "type": "function",
        "name": "delete_note",
        "description": "Delete a saved note by its numeric ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "note_id": {"type": "integer", "description": "The numeric ID of the note"},
            },
            "required": ["note_id"],
        },
    },
    {
        "type": "function",
        "name": "schedule_reminder",
        "description": "Schedule a timed proactive reminder alert (sent to Telegram/Web when due). Provide either minutes_from_now or an ISO run_at datetime.",
        "parameters": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "What to remind the user about"},
                "minutes_from_now": {"type": "integer", "description": "Optional number of minutes from now (e.g. 15)"},
                "run_at": {"type": "string", "description": "Optional local ISO datetime, e.g. '2026-12-21T09:00:00'"},
            },
            "required": ["message"],
        },
    },
    {
        "type": "function",
        "name": "list_reminders",
        "description": "List scheduled reminders.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Filter by 'pending', 'sent', or 'all'"},
            },
        },
    },
    {
        "type": "function",
        "name": "get_current_datetime",
        "description": "Return the current local date, time, day of week, and timezone.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "calculate",
        "description": "Evaluate a math expression safely (supports +, -, *, /, **, sqrt, sin, cos, log, pi, e, etc.).",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Math expression, e.g. 'sqrt(144) + 25 * 4'"},
            },
            "required": ["expression"],
        },
    },
    {
        "type": "function",
        "name": "web_search",
        "description": "Search the live web for up-to-date information, news, prices, or facts. Returns titles, URLs, and snippets.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "max_results": {"type": "integer", "description": "Number of results (default 5)"},
            },
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "fetch_webpage",
        "description": "Fetch and extract readable text content from a webpage URL.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Full URL starting with http:// or https://"},
            },
            "required": ["url"],
        },
    },
    {
        "type": "function",
        "name": "list_workspace_files",
        "description": "List all files saved in the personal agent's local workspace folder.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "read_workspace_file",
        "description": "Read a text file from the personal agent's local workspace folder.",
        "parameters": {
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Relative path inside workspace, e.g. 'plan.md'"},
            },
            "required": ["filename"],
        },
    },
    {
        "type": "function",
        "name": "write_workspace_file",
        "description": "Create or overwrite a text file in the personal agent's local workspace folder.",
        "parameters": {
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Relative path inside workspace, e.g. 'draft.txt'"},
                "content": {"type": "string", "description": "File contents to write"},
            },
            "required": ["filename", "content"],
        },
    },
    {
        "type": "function",
        "name": "create_website",
        "description": "Build and publish a complete, modern, responsive single-file HTML/CSS/JS website hosted live at /sites/<slug>. Always write rich, polished CSS (modern typography, gradients, animations, responsive layout, RTL for Hebrew) and return the clickable /sites/<slug> link to the user.",
        "parameters": {
            "type": "object",
            "properties": {
                "slug": {"type": "string", "description": "Short English URL slug, e.g. 'fitness-studio' or 'my-portfolio'"},
                "title": {"type": "string", "description": "Human-readable website title"},
                "html_code": {"type": "string", "description": "Complete self-contained HTML5 document including <style> and optional <script>"},
            },
            "required": ["slug", "title", "html_code"],
        },
    },
    {
        "type": "function",
        "name": "list_websites",
        "description": "List all live websites created by the agent and their URLs.",
        "parameters": {"type": "object", "properties": {}},
    },
]
