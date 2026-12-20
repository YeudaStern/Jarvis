import ast
import base64
import contextvars
import math
import operator
import re
import uuid
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from google import genai

from config import GEMINI_API_KEY, WORKSPACE_DIR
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
    update_user_settings,
)

# Per-request execution context (isolates multi-user tools cleanly)
CURRENT_USER_ID: contextvars.ContextVar[int] = contextvars.ContextVar("current_user_id", default=1)
CURRENT_GEMINI_KEY: contextvars.ContextVar[str] = contextvars.ContextVar("current_gemini_key", default="")


def _uid() -> int:
    return CURRENT_USER_ID.get()


def _user_workspace_root(user_id: int | None = None) -> Path:
    uid = user_id if user_id is not None else _uid()
    root = (Path(WORKSPACE_DIR).resolve() / f"u_{uid}").resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_workspace_path(filename: str, user_id: int | None = None) -> Path:
    root = _user_workspace_root(user_id)
    target = (root / filename).resolve()
    if root != target and root not in target.parents:
        raise ValueError("Access denied: path escapes workspace directory")
    return target


# --- Memory Tools ---

def remember_fact(key: str, value: str, category: str = "general") -> dict:
    msg = db_save_fact(key, value, category=category, user_id=_uid())
    return {"status": "ok", "message": msg, "key": key, "value": value, "category": category}


def recall_facts(category: str = "") -> dict:
    facts = list_facts_detailed(category=category or None, user_id=_uid())
    return {"count": len(facts), "facts": facts}


def forget_fact(key: str) -> dict:
    msg = db_delete_fact(key, user_id=_uid())
    return {"status": "ok", "message": msg}


def set_agent_name(new_name: str) -> dict:
    """Rename the personal AI assistant for the current user and persist it."""
    clean = (new_name or "").strip()[:40]
    if not clean:
        return {"error": "Name cannot be empty"}
    update_user_settings(_uid(), {"agent_name": clean})
    return {"status": "ok", "agent_name": clean, "message": f"Agent renamed to {clean}"}


def search_memory(query: str) -> dict:
    return search_all_memory(query, user_id=_uid())


# --- Task Tools ---

def add_task(title: str, due_date: str = "", priority: str = "medium", notes: str = "") -> dict:
    task = db_add_task(title=title, due_date=due_date, priority=priority, notes=notes, user_id=_uid())
    return {"status": "ok", "task": task}


def list_tasks(status: str = "pending") -> dict:
    st = None if status == "all" else status
    tasks = db_list_tasks(status=st, user_id=_uid())
    return {"count": len(tasks), "tasks": tasks}


def complete_task(task_id: int) -> dict:
    task = update_task_status(int(task_id), "done", user_id=_uid())
    if not task:
        return {"status": "error", "message": f"Task #{task_id} not found"}
    return {"status": "ok", "task": task}


def delete_task(task_id: int) -> dict:
    ok = db_delete_task(int(task_id), user_id=_uid())
    return {"status": "ok" if ok else "not_found", "task_id": int(task_id)}


# --- Note Tools ---

def save_note(title: str, content: str, tags: str = "") -> dict:
    note = db_save_note(title=title, content=content, tags=tags, user_id=_uid())
    return {"status": "ok", "note": note}


def search_notes(query: str = "") -> dict:
    notes = db_list_notes(query=query or None, user_id=_uid())
    return {"count": len(notes), "notes": notes}


def delete_note(note_id: int) -> dict:
    ok = db_delete_note(int(note_id), user_id=_uid())
    return {"status": "ok" if ok else "not_found", "note_id": int(note_id)}


# --- Reminder Tools ---

def schedule_reminder(message: str, minutes_from_now: int = 0, run_at: str = "") -> dict:
    if run_at and run_at.strip():
        target_iso = run_at.strip()
    elif minutes_from_now and int(minutes_from_now) > 0:
        target_iso = (datetime.now() + timedelta(minutes=int(minutes_from_now))).isoformat(timespec="seconds")
    else:
        return {"error": "Provide either minutes_from_now (> 0) or run_at (YYYY-MM-DDTHH:MM:SS)"}
    rem = db_add_reminder(message=message, run_at=target_iso, user_id=_uid())
    return {"status": "ok", "reminder": rem}


def list_reminders(status: str = "pending") -> dict:
    st = None if status == "all" else status
    rems = db_list_reminders(status=st, user_id=_uid())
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


def _clean_ddg_url(href: str) -> str:
    if "uddg=" in href:
        qs = parse_qs(urlparse(href).query)
        if "uddg" in qs and qs["uddg"]:
            return unquote(qs["uddg"][0])
    return href


def web_search(query: str, max_results: int = 5) -> dict:
    """Free live web search via DuckDuckGo HTML, DDG Lite, and Bing RSS fallback."""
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

            if not results:
                resp2 = client.post("https://lite.duckduckgo.com/lite/", data={"q": query})
                if resp2.status_code == 200:
                    links = re.findall(r'(?is)<a[^>]+class="result-link"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', resp2.text)
                    snips = re.findall(r'(?is)<td[^>]+class="result-snippet"[^>]*>(.*?)</td>', resp2.text)
                    for i, (href, title_html) in enumerate(links[:max_results]):
                        title = unescape(re.sub(r"<[^>]+>", "", title_html)).strip()
                        snippet = unescape(re.sub(r"<[^>]+>", "", snips[i])).strip() if i < len(snips) else ""
                        results.append({"title": title, "url": _clean_ddg_url(href), "snippet": snippet})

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
        with httpx.Client(follow_redirects=True, timeout=15.0, headers={"User-Agent": "JarvisPersonalAgent/2.0"}) as client:
            resp = client.get(url)
            resp.raise_for_status()
            html = resp.text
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


# --- Workspace & Export Tools ---

def list_workspace_files() -> dict:
    root = _user_workspace_root()
    files = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            files.append({
                "path": str(p.relative_to(root)).replace("\\", "/"),
                "size_bytes": p.stat().st_size,
            })
    return {"count": len(files), "files": files}


def read_workspace_file(filename: str, max_chars: int = 12000) -> dict:
    try:
        path = _safe_workspace_path(filename)
        if not path.exists() or not path.is_file():
            return {"error": f"File not found: {filename}"}
        text = path.read_text(encoding="utf-8", errors="replace")
        return {"filename": filename, "content": text[:max_chars], "truncated": len(text) > max_chars}
    except Exception as e:
        return {"error": str(e)}


def write_workspace_file(filename: str, content: str) -> dict:
    try:
        path = _safe_workspace_path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {"status": "ok", "filename": filename, "size_bytes": path.stat().st_size}
    except Exception as e:
        return {"error": str(e)}


def export_file(filename: str, content: str) -> dict:
    """Create a downloadable file for the user at /api/exports/<filename>."""
    safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(filename).name).strip("._") or "export.txt"
    try:
        path = _safe_workspace_path(f"exports/{safe_name}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {
            "status": "ok",
            "filename": safe_name,
            "download_url": f"/api/exports/{safe_name}",
            "size_bytes": path.stat().st_size,
        }
    except Exception as e:
        return {"error": str(e)}


# --- Image Generation Tool ---

def generate_image(prompt: str, aspect_ratio: str = "1:1") -> dict:
    """Generate an image using Gemini Nano Banana models and save to user's gallery."""
    key = CURRENT_GEMINI_KEY.get() or GEMINI_API_KEY
    if not key:
        return {"error": "No Gemini API key configured for image generation."}

    client = genai.Client(api_key=key, http_options={"timeout": 120_000, "retry_options": {"attempts": 1}})
    image_models = ["gemini-3.1-flash-lite-image", "gemini-nano-banana-2.1", "gemini-nano-banana-3"]
    last_err = None

    for img_model in image_models:
        try:
            resp = client.interactions.create(
                model=img_model,
                input=prompt,
                response_modalities=["image"],
                response_format={"type": "image", "aspect_ratio": aspect_ratio or "1:1"},
            )
            img = getattr(resp, "output_image", None)
            if img and getattr(img, "data", None):
                mime = getattr(img, "mime_type", "image/png") or "image/png"
                ext = "jpg" if "jpeg" in mime or "jpg" in mime else "png"
                fname = f"img_{uuid.uuid4().hex[:10]}.{ext}"
                path = _safe_workspace_path(f"images/{fname}")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(base64.b64decode(img.data))
                return {
                    "status": "ok",
                    "model": img_model,
                    "filename": fname,
                    "image_url": f"/api/media/{fname}",
                    "prompt": prompt,
                }
        except Exception as e:
            last_err = str(e)
            continue

    return {
        "error": f"Image generation unavailable on current API tier ({last_err}). Tip: add a paid Gemini API key in Personal Settings to unlock Nano Banana image generation."
    }


# --- Website Builder Tools ---

def _sanitize_slug(slug: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "-", (slug or "").strip().lower()).strip("-")
    return clean or f"site-{datetime.now().strftime('%H%M%S')}"


def create_website(slug: str, title: str, html_code: str) -> dict:
    """Create or update a full designed HTML/CSS/JS website hosted live at /sites/<uid>/<slug>."""
    uid = _uid()
    safe_slug = _sanitize_slug(slug)
    rel_path = f"sites/{safe_slug}/index.html"
    try:
        path = _safe_workspace_path(rel_path, user_id=uid)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html_code, encoding="utf-8")
        return {
            "status": "ok",
            "slug": safe_slug,
            "title": title,
            "url": f"/sites/{uid}/{safe_slug}",
            "size_bytes": path.stat().st_size,
            "message": f"Website '{title}' published live at /sites/{uid}/{safe_slug}",
        }
    except Exception as e:
        return {"error": str(e)}


def list_websites(user_id: int | None = None) -> dict:
    uid = user_id if user_id is not None else _uid()
    try:
        sites_root = _safe_workspace_path("sites", user_id=uid)
        sites_root.mkdir(parents=True, exist_ok=True)
        sites = []
        for d in sorted(sites_root.iterdir()):
            idx = d / "index.html"
            if d.is_dir() and idx.exists():
                sites.append({
                    "slug": d.name,
                    "url": f"/sites/{uid}/{d.name}",
                    "size_bytes": idx.stat().st_size,
                    "updated_at": datetime.fromtimestamp(idx.stat().st_mtime).isoformat(timespec="seconds"),
                })
        return {"count": len(sites), "sites": sites}
    except Exception as e:
        return {"error": str(e), "sites": []}


# --- Registry ---

TOOL_FUNCTIONS = {
    "remember_fact": remember_fact,
    "recall_facts": recall_facts,
    "forget_fact": forget_fact,
    "set_agent_name": set_agent_name,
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
    "export_file": export_file,
    "generate_image": generate_image,
    "create_website": create_website,
    "list_websites": list_websites,
}

CUSTOM_TOOL_DECLARATIONS = [
    {
        "type": "function",
        "name": "remember_fact",
        "description": "Save a persistent personal fact, preference, goal, or detail about the user into long-term memory.",
        "parameters": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "description": "Short unique label for the fact"},
                "value": {"type": "string", "description": "The information to remember"},
                "category": {"type": "string", "description": "profile, preference, work, goal, relationship, or general"},
            },
            "required": ["key", "value"],
        },
    },
    {
        "type": "function",
        "name": "recall_facts",
        "description": "Retrieve all stored personal facts from long-term memory.",
        "parameters": {"type": "object", "properties": {"category": {"type": "string"}}},
    },
    {
        "type": "function",
        "name": "forget_fact",
        "description": "Delete a stored fact from long-term memory by key.",
        "parameters": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"],
        },
    },
    {
        "type": "function",
        "name": "set_agent_name",
        "description": "Change and permanently remember the assistant's own name when the user asks to rename the bot (e.g. 'קוראים לך מעכשיו פריידי' or 'change your name to Nova').",
        "parameters": {
            "type": "object",
            "properties": {
                "new_name": {"type": "string", "description": "The new name for the AI assistant"},
            },
            "required": ["new_name"],
        },
    },
    {
        "type": "function",
        "name": "search_memory",
        "description": "Search across stored facts, tasks, notes, and past messages.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "add_task",
        "description": "Add a personal task or to-do item.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "due_date": {"type": "string"},
                "priority": {"type": "string", "description": "low, medium, or high"},
                "notes": {"type": "string"},
            },
            "required": ["title"],
        },
    },
    {
        "type": "function",
        "name": "list_tasks",
        "description": "List the user's tasks.",
        "parameters": {"type": "object", "properties": {"status": {"type": "string"}}},
    },
    {
        "type": "function",
        "name": "complete_task",
        "description": "Mark a task completed by numeric ID.",
        "parameters": {
            "type": "object",
            "properties": {"task_id": {"type": "integer"}},
            "required": ["task_id"],
        },
    },
    {
        "type": "function",
        "name": "delete_task",
        "description": "Delete a task by numeric ID.",
        "parameters": {
            "type": "object",
            "properties": {"task_id": {"type": "integer"}},
            "required": ["task_id"],
        },
    },
    {
        "type": "function",
        "name": "save_note",
        "description": "Save a personal note or draft.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "tags": {"type": "string"},
            },
            "required": ["title", "content"],
        },
    },
    {
        "type": "function",
        "name": "search_notes",
        "description": "List or search saved notes.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}},
    },
    {
        "type": "function",
        "name": "delete_note",
        "description": "Delete a note by numeric ID.",
        "parameters": {
            "type": "object",
            "properties": {"note_id": {"type": "integer"}},
            "required": ["note_id"],
        },
    },
    {
        "type": "function",
        "name": "schedule_reminder",
        "description": "Schedule a timed proactive reminder alert (sent to Telegram/WhatsApp/Web).",
        "parameters": {
            "type": "object",
            "properties": {
                "message": {"type": "string"},
                "minutes_from_now": {"type": "integer"},
                "run_at": {"type": "string", "description": "Optional ISO datetime YYYY-MM-DDTHH:MM:SS"},
            },
            "required": ["message"],
        },
    },
    {
        "type": "function",
        "name": "list_reminders",
        "description": "List scheduled reminders.",
        "parameters": {"type": "object", "properties": {"status": {"type": "string"}}},
    },
    {
        "type": "function",
        "name": "get_current_datetime",
        "description": "Return the current local date, time, and day of week.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "calculate",
        "description": "Evaluate a math expression safely.",
        "parameters": {
            "type": "object",
            "properties": {"expression": {"type": "string"}},
            "required": ["expression"],
        },
    },
    {
        "type": "function",
        "name": "web_search",
        "description": "Search the live web for up-to-date information, news, prices, or facts.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "max_results": {"type": "integer"},
            },
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "fetch_webpage",
        "description": "Fetch and extract readable text from a URL.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
    },
    {
        "type": "function",
        "name": "list_workspace_files",
        "description": "List files in the user's personal workspace.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "read_workspace_file",
        "description": "Read a text file from the user's workspace.",
        "parameters": {
            "type": "object",
            "properties": {"filename": {"type": "string"}},
            "required": ["filename"],
        },
    },
    {
        "type": "function",
        "name": "write_workspace_file",
        "description": "Write a text file into the user's workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "filename": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["filename", "content"],
        },
    },
    {
        "type": "function",
        "name": "export_file",
        "description": "Create a downloadable file (e.g. report.md, data.csv, script.py, config.json, page.html) and return its download URL.",
        "parameters": {
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Filename with extension, e.g. 'plan.md' or 'script.py'"},
                "content": {"type": "string", "description": "Full content of the file"},
            },
            "required": ["filename", "content"],
        },
    },
    {
        "type": "function",
        "name": "generate_image",
        "description": "Generate an AI image from a detailed visual prompt and return its live URL to display in chat.",
        "parameters": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Detailed English or Hebrew description of the image to generate"},
                "aspect_ratio": {"type": "string", "description": "Aspect ratio: 1:1, 16:9, 9:16, 4:3, or 3:4"},
            },
            "required": ["prompt"],
        },
    },
    {
        "type": "function",
        "name": "create_website",
        "description": "Build and publish a complete, modern, responsive single-file HTML/CSS/JS website hosted live at /sites/<uid>/<slug>. Return the clickable link to the user.",
        "parameters": {
            "type": "object",
            "properties": {
                "slug": {"type": "string", "description": "Short English URL slug, e.g. 'fitness-studio'"},
                "title": {"type": "string", "description": "Website title"},
                "html_code": {"type": "string", "description": "Complete self-contained HTML5 document"},
            },
            "required": ["slug", "title", "html_code"],
        },
    },
    {
        "type": "function",
        "name": "list_websites",
        "description": "List all live websites created by the user.",
        "parameters": {"type": "object", "properties": {}},
    },
]
