import base64
import json
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from channels.telegram_bot import TelegramChannel
from channels.whatsapp import WhatsAppChannel
from config import (
    AGENT_NAME,
    AVAILABLE_MODELS,
    DEFAULT_MODEL,
    DEFAULT_THINKING_LEVEL,
    PERSONALITY_PROMPTS,
    THINKING_LEVELS,
    WORK_MODES,
    WORKSPACE_DIR,
    get_env,
    update_env_vars,
)
from core.agent import Agent
from core.auth import clear_auth_cookie, get_current_user, set_auth_cookie
from core.scheduler import ReminderScheduler
from memory.db import (
    add_task,
    authenticate_user,
    change_user_password,
    clear_all_facts,
    create_feed_item,
    create_idea,
    create_space,
    create_user,
    delete_fact,
    delete_feed_item,
    delete_idea,
    delete_message,
    delete_note,
    delete_reminder,
    delete_session,
    delete_space,
    delete_task,
    ensure_session,
    get_recent_messages,
    get_session,
    get_user_settings,
    get_user_stats,
    init_db,
    list_facts_detailed,
    list_feed_items,
    list_ideas,
    list_notes,
    list_reminders,
    list_sessions,
    list_spaces,
    list_tasks,
    reset_password_with_recovery,
    save_fact,
    save_note,
    update_task_status,
    update_user_settings,
)
from tools.builtin import list_websites

STATIC_DIR = Path(__file__).parent / "static"
agent: Optional[Agent] = None
telegram_channel: Optional[TelegramChannel] = None
whatsapp_channel: Optional[WhatsAppChannel] = None
scheduler: Optional[ReminderScheduler] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global agent, telegram_channel, whatsapp_channel, scheduler
    init_db()
    agent = Agent()
    telegram_channel = TelegramChannel(agent)
    whatsapp_channel = WhatsAppChannel(agent)
    scheduler = ReminderScheduler(
        telegram_channel=telegram_channel,
        whatsapp_channel=whatsapp_channel,
    )

    scheduler.start()
    if get_env("TELEGRAM_BOT_TOKEN"):
        await telegram_channel.start()

    yield

    if scheduler:
        scheduler.stop()
    if telegram_channel:
        await telegram_channel.stop()


app = FastAPI(title=f"{AGENT_NAME} - Personal AI Agent", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def require_user(request: Request) -> dict:
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def _safe_settings_payload(settings: dict) -> dict:
    return {
        "agent_name": settings.get("agent_name", AGENT_NAME),
        "personality": settings.get("personality", "direct"),
        "custom_instructions": settings.get("custom_instructions", ""),
        "default_model": settings.get("default_model", DEFAULT_MODEL),
        "default_thinking": settings.get("default_thinking", DEFAULT_THINKING_LEVEL),
        "default_mode": settings.get("default_mode", "assistant"),
        "theme_mode": settings.get("theme_mode", "dark"),
        "accent_theme": settings.get("accent_theme", "ironman"),
        "avatar_hero": settings.get("avatar_hero", "jarvis"),
        "feed_prompt": settings.get("feed_prompt", ""),
        "daily_briefing_enabled": bool(settings.get("daily_briefing_enabled", 0)),
        "daily_briefing_hour": settings.get("daily_briefing_hour", "08:00"),
        "has_gemini_key": bool(settings.get("gemini_api_key")),
        "has_anthropic_key": bool(settings.get("anthropic_api_key")),
        "has_openai_key": bool(settings.get("openai_api_key")),
    }


# --- Pydantic Models ---

class AuthRequest(BaseModel):
    username: str
    password: str
    display_name: str = ""
    recovery_word: str = ""
    remember: bool = True


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    recovery_word: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    username: str
    recovery_word: str
    new_password: str
    remember: bool = True


class SettingsUpdateRequest(BaseModel):
    agent_name: Optional[str] = None
    personality: Optional[str] = None
    custom_instructions: Optional[str] = None
    default_model: Optional[str] = None
    default_thinking: Optional[str] = None
    default_mode: Optional[str] = None
    theme_mode: Optional[str] = None
    accent_theme: Optional[str] = None
    avatar_hero: Optional[str] = None
    feed_prompt: Optional[str] = None
    daily_briefing_enabled: Optional[bool] = None
    daily_briefing_hour: Optional[str] = None
    gemini_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None


class SpaceRequest(BaseModel):
    name: str
    icon: str = "✨"
    instructions: str = ""


class IdeaRequest(BaseModel):
    title: str
    description: str = ""
    category: str = "general"


class FeedItemRequest(BaseModel):
    title: str
    summary: str
    topic: str = "כללי"
    prompt: str = ""


class CreateSessionRequest(BaseModel):
    title: str = "שיחה חדשה"
    model: str = DEFAULT_MODEL


class FactRequest(BaseModel):
    key: str
    value: str
    category: str = "general"


class TaskRequest(BaseModel):
    title: str
    due_date: str = ""
    priority: str = "medium"
    notes: str = ""


class TaskUpdateRequest(BaseModel):
    status: str


class NoteRequest(BaseModel):
    title: str
    content: str
    tags: str = ""


class TelegramConfigRequest(BaseModel):
    bot_token: str
    allowed_users: str = ""


class WhatsAppConfigRequest(BaseModel):
    verify_token: str = "nova_verify_token"
    access_token: str = ""
    phone_number_id: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_number: str = "whatsapp:+14155238886"
    allowed_numbers: str = ""


# --- Frontend & Public Sites ---

@app.get("/")
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return {"status": "ok", "agent": AGENT_NAME}
    return FileResponse(
        str(index_file),
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/sites/{uid}/{slug}", response_class=HTMLResponse)
def serve_user_website(uid: int, slug: str):
    safe = "".join(c for c in slug if c.isalnum() or c in ("-", "_"))
    site_file = Path(WORKSPACE_DIR).resolve() / f"u_{uid}" / "sites" / safe / "index.html"
    if not site_file.exists() or not site_file.is_file():
        raise HTTPException(status_code=404, detail="Website not found")
    return HTMLResponse(site_file.read_text(encoding="utf-8", errors="replace"))


@app.get("/health")
def health():
    return {
        "status": "ok",
        "agent": AGENT_NAME,
        "keep_alive": bool(get_env("RENDER_EXTERNAL_URL") or get_env("KEEP_ALIVE_URL")),
        "telegram_running": telegram_channel.running if telegram_channel else False,
    }


@app.get("/api/config")
def api_config():
    return {
        "agent_name": AGENT_NAME,
        "default_model": DEFAULT_MODEL,
        "default_thinking_level": DEFAULT_THINKING_LEVEL,
        "models": AVAILABLE_MODELS,
        "thinking_levels": THINKING_LEVELS,
        "personalities": list(PERSONALITY_PROMPTS.keys()),
        "work_modes": WORK_MODES,
    }


# --- Auth Endpoints ---

@app.get("/api/auth/me")
def api_auth_me(request: Request):
    user = get_current_user(request)
    if not user:
        return {"authenticated": False}
    settings = get_user_settings(user["id"])
    return {
        "authenticated": True,
        "user": user,
        "settings": _safe_settings_payload(settings),
        "stats": get_user_stats(user["id"]),
    }


@app.post("/api/auth/register")
def api_auth_register(req: AuthRequest, request: Request, response: Response):
    try:
        user = create_user(req.username, req.password, display_name=req.display_name, recovery_word=req.recovery_word)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    token = set_auth_cookie(request, response, user["id"], user["username"], remember=req.remember)
    settings = get_user_settings(user["id"])
    return {
        "authenticated": True,
        "token": token,
        "user": user,
        "settings": _safe_settings_payload(settings),
        "stats": get_user_stats(user["id"]),
    }


@app.post("/api/auth/login")
def api_auth_login(req: AuthRequest, request: Request, response: Response):
    user = authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="שם משתמש או סיסמה שגויים")
    token = set_auth_cookie(request, response, user["id"], user["username"], remember=req.remember)
    settings = get_user_settings(user["id"])
    return {
        "authenticated": True,
        "token": token,
        "user": user,
        "settings": _safe_settings_payload(settings),
        "stats": get_user_stats(user["id"]),
    }


@app.post("/api/auth/reset-password")
def api_auth_reset_password(req: ResetPasswordRequest, request: Request, response: Response):
    try:
        user = reset_password_with_recovery(req.username, req.recovery_word, req.new_password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    token = set_auth_cookie(request, response, user["id"], user["username"], remember=req.remember)
    settings = get_user_settings(user["id"])
    return {
        "authenticated": True,
        "token": token,
        "user": user,
        "settings": _safe_settings_payload(settings),
        "stats": get_user_stats(user["id"]),
    }


@app.post("/api/auth/change-password")
def api_auth_change_password(req: ChangePasswordRequest, user: dict = Depends(require_user)):
    try:
        change_user_password(user["id"], req.current_password, req.new_password, recovery_word=req.recovery_word)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "ok", "message": "הסיסמה עודכנה בהצלחה"}


@app.post("/api/auth/logout")
def api_auth_logout(response: Response):
    clear_auth_cookie(response)
    return {"authenticated": False}


# --- Personal Settings & BYOK ---

@app.get("/api/settings")
def api_get_settings(user: dict = Depends(require_user)):
    return {
        "settings": _safe_settings_payload(get_user_settings(user["id"])),
        "stats": get_user_stats(user["id"]),
    }


@app.put("/api/settings")
def api_update_settings(req: SettingsUpdateRequest, user: dict = Depends(require_user)):
    payload = req.model_dump(exclude_none=True)
    if "daily_briefing_enabled" in payload:
        payload["daily_briefing_enabled"] = 1 if payload["daily_briefing_enabled"] else 0
    # Only overwrite API keys if non-empty string was explicitly sent (or "__CLEAR__" to remove)
    for k in ("gemini_api_key", "anthropic_api_key", "openai_api_key"):
        if k in payload:
            if payload[k] == "__CLEAR__":
                payload[k] = ""
            elif not payload[k].strip():
                payload.pop(k)
    updated = update_user_settings(user["id"], payload)
    return {"settings": _safe_settings_payload(updated), "stats": get_user_stats(user["id"])}


# --- Chat Streaming ---

@app.post("/api/chat/stream")
async def chat_stream(
    user: dict = Depends(require_user),
    session_id: str = Form("default"),
    message: str = Form(""),
    model: str = Form(DEFAULT_MODEL),
    thinking_level: str = Form(DEFAULT_THINKING_LEVEL),
    mode: str = Form("assistant"),
    enable_web_search: bool = Form(True),
    enable_code_execution: bool = Form(False),
    file: Optional[UploadFile] = File(None),
):
    attachment = None
    if file and file.filename:
        raw = await file.read()
        mime = file.content_type or "application/octet-stream"
        if mime.startswith("image/"):
            attachment = {
                "filename": file.filename,
                "mime_type": mime,
                "data": base64.b64encode(raw).decode("utf-8"),
            }
        else:
            attachment = {
                "filename": file.filename,
                "mime_type": mime,
                "text_content": raw.decode("utf-8", errors="replace"),
                "data": True,
            }

    if not message.strip() and not attachment:
        raise HTTPException(status_code=400, detail="Message or attachment is required")

    uid = user["id"]

    def event_generator():
        for event in agent.stream_run(
            session_id,
            message,
            user_id=uid,
            model=model,
            thinking_level=thinking_level,
            mode=mode,
            enable_web_search=enable_web_search,
            enable_code_execution=enable_code_execution,
            attachment=attachment,
        ):
            payload = json.dumps(event, ensure_ascii=False, default=str)
            yield f"data: {payload}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


# --- Sessions & Export ---

@app.get("/api/sessions")
def api_list_sessions(user: dict = Depends(require_user)):
    return {"sessions": list_sessions(user_id=user["id"])}


@app.post("/api/sessions")
def api_create_session(req: CreateSessionRequest, user: dict = Depends(require_user)):
    session = ensure_session(None, title=req.title, model=req.model, user_id=user["id"])
    return {"session": session}


@app.get("/api/sessions/{session_id}/messages")
def api_get_messages(session_id: str, user: dict = Depends(require_user)):
    sess = get_session(session_id, user_id=user["id"])
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session_id": session_id, "messages": get_recent_messages(session_id, limit=150)}


@app.get("/api/sessions/{session_id}/export")
def api_export_session(session_id: str, fmt: str = "md", user: dict = Depends(require_user)):
    sess = get_session(session_id, user_id=user["id"])
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    msgs = get_recent_messages(session_id, limit=500)
    if fmt == "json":
        content = json.dumps({"session": sess, "messages": msgs}, ensure_ascii=False, indent=2)
        media = "application/json"
        ext = "json"
    elif fmt == "txt":
        content = "\n\n".join(f"[{m['role'].upper()}] {m['content']}" for m in msgs)
        media = "text/plain"
        ext = "txt"
    else:
        lines = [f"# {sess['title']}\n"]
        for m in msgs:
            who = "👤 You" if m["role"] == "user" else "🤖 Agent"
            lines.append(f"### {who}\n{m['content']}\n")
        content = "\n".join(lines)
        media = "text/markdown"
        ext = "md"
    return Response(
        content=content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="chat-{session_id}.{ext}"'},
    )


@app.delete("/api/sessions/{session_id}")
def api_delete_session(session_id: str, user: dict = Depends(require_user)):
    return {"deleted": delete_session(session_id, user_id=user["id"]), "session_id": session_id}


@app.delete("/api/messages/{message_id}")
def api_delete_message(message_id: int, user: dict = Depends(require_user)):
    return {"deleted": delete_message(message_id, user_id=user["id"]), "message_id": message_id}


# --- Media, Exports & Websites Studio ---

@app.get("/api/media/{filename}")
def api_get_media(filename: str, user: dict = Depends(require_user)):
    safe = Path(filename).name
    path = Path(WORKSPACE_DIR).resolve() / f"u_{user['id']}" / "images" / safe
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(str(path))


@app.get("/api/exports/{filename}")
def api_get_export(filename: str, user: dict = Depends(require_user)):
    safe = Path(filename).name
    path = Path(WORKSPACE_DIR).resolve() / f"u_{user['id']}" / "exports" / safe
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(path), filename=safe)


@app.get("/api/websites")
def api_list_websites(user: dict = Depends(require_user)):
    return list_websites(user_id=user["id"])


@app.delete("/api/websites/{slug}")
def api_delete_website(slug: str, user: dict = Depends(require_user)):
    safe = "".join(c for c in slug if c.isalnum() or c in ("-", "_"))
    target = Path(WORKSPACE_DIR).resolve() / f"u_{user['id']}" / "sites" / safe
    if target.exists() and target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
        return {"deleted": True, "slug": safe}
    return {"deleted": False, "slug": safe}


# --- Memory, Tasks, Notes, Reminders ---

@app.get("/api/memory")
def api_list_memory(user: dict = Depends(require_user)):
    return {"facts": list_facts_detailed(user_id=user["id"])}


@app.post("/api/memory")
def api_save_memory(req: FactRequest, user: dict = Depends(require_user)):
    if not req.key.strip() or not req.value.strip():
        raise HTTPException(status_code=400, detail="Key and value are required")
    msg = save_fact(req.key, req.value, category=req.category, user_id=user["id"])
    return {"status": "ok", "message": msg, "facts": list_facts_detailed(user_id=user["id"])}


@app.delete("/api/memory/{key}")
def api_delete_memory(key: str, user: dict = Depends(require_user)):
    return {"status": "ok", "message": delete_fact(key, user_id=user["id"])}


@app.delete("/api/memory")
def api_clear_memory(user: dict = Depends(require_user)):
    return {"deleted": clear_all_facts(user_id=user["id"])}


@app.get("/api/tasks")
def api_list_tasks(status: Optional[str] = None, user: dict = Depends(require_user)):
    return {"tasks": list_tasks(status=status, user_id=user["id"])}


@app.post("/api/tasks")
def api_create_task(req: TaskRequest, user: dict = Depends(require_user)):
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    return {"task": add_task(req.title, due_date=req.due_date, priority=req.priority, notes=req.notes, user_id=user["id"])}


@app.patch("/api/tasks/{task_id}")
def api_update_task(task_id: int, req: TaskUpdateRequest, user: dict = Depends(require_user)):
    task = update_task_status(task_id, req.status, user_id=user["id"])
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"task": task}


@app.delete("/api/tasks/{task_id}")
def api_delete_task(task_id: int, user: dict = Depends(require_user)):
    return {"deleted": delete_task(task_id, user_id=user["id"]), "task_id": task_id}


@app.get("/api/notes")
def api_list_notes(q: Optional[str] = None, user: dict = Depends(require_user)):
    return {"notes": list_notes(query=q, user_id=user["id"])}


@app.post("/api/notes")
def api_create_note(req: NoteRequest, user: dict = Depends(require_user)):
    if not req.title.strip() or not req.content.strip():
        raise HTTPException(status_code=400, detail="Title and content are required")
    return {"note": save_note(req.title, req.content, tags=req.tags, user_id=user["id"])}


@app.delete("/api/notes/{note_id}")
def api_delete_note(note_id: int, user: dict = Depends(require_user)):
    return {"deleted": delete_note(note_id, user_id=user["id"]), "note_id": note_id}


@app.get("/api/reminders")
def api_list_reminders(user: dict = Depends(require_user)):
    return {"reminders": list_reminders(user_id=user["id"])}


@app.delete("/api/reminders/{reminder_id}")
def api_delete_reminder(reminder_id: int, user: dict = Depends(require_user)):
    return {"deleted": delete_reminder(reminder_id, user_id=user["id"])}


@app.get("/api/alerts")
def api_pop_alerts(user: dict = Depends(require_user)):
    return {"alerts": scheduler.pop_alerts(user_id=user["id"]) if scheduler else []}


# --- Spaces, Ideas & Feed ---

@app.get("/api/spaces")
def api_list_spaces(user: dict = Depends(require_user)):
    return {"spaces": list_spaces(user_id=user["id"])}


@app.post("/api/spaces")
def api_create_space(req: SpaceRequest, user: dict = Depends(require_user)):
    if not req.name.strip():
        raise HTTPException(status_code=400, detail="Space name is required")
    return {"space": create_space(req.name, icon=req.icon, instructions=req.instructions, user_id=user["id"])}


@app.delete("/api/spaces/{space_id}")
def api_delete_space(space_id: int, user: dict = Depends(require_user)):
    return {"deleted": delete_space(space_id, user_id=user["id"]), "space_id": space_id}


@app.get("/api/ideas")
def api_list_ideas(user: dict = Depends(require_user)):
    return {"ideas": list_ideas(user_id=user["id"])}


@app.post("/api/ideas")
def api_create_idea(req: IdeaRequest, user: dict = Depends(require_user)):
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    return {"idea": create_idea(req.title, description=req.description, category=req.category, user_id=user["id"])}


@app.delete("/api/ideas/{idea_id}")
def api_delete_idea(idea_id: int, user: dict = Depends(require_user)):
    return {"deleted": delete_idea(idea_id, user_id=user["id"]), "idea_id": idea_id}


@app.get("/api/feed")
def api_list_feed(user: dict = Depends(require_user)):
    settings = get_user_settings(user["id"])
    return {
        "items": list_feed_items(user_id=user["id"]),
        "feed_prompt": settings.get("feed_prompt", ""),
    }


@app.post("/api/feed")
def api_create_feed_item(req: FeedItemRequest, user: dict = Depends(require_user)):
    if not req.title.strip() or not req.summary.strip():
        raise HTTPException(status_code=400, detail="Title and summary are required")
    return {
        "item": create_feed_item(
            req.title,
            req.summary,
            topic=req.topic,
            prompt=req.prompt,
            user_id=user["id"],
        )
    }


@app.delete("/api/feed/{item_id}")
def api_delete_feed_item(item_id: int, user: dict = Depends(require_user)):
    return {"deleted": delete_feed_item(item_id, user_id=user["id"]), "item_id": item_id}


# --- Channels Management & WhatsApp Webhooks ---

@app.get("/api/channels/status")
def api_channels_status(user: dict = Depends(require_user)):
    return {
        "telegram": telegram_channel.status() if telegram_channel else {},
        "whatsapp": whatsapp_channel.status() if whatsapp_channel else {},
        "scheduler_running": bool(scheduler and scheduler.scheduler.running),
        "keep_alive_active": bool(get_env("RENDER_EXTERNAL_URL") or get_env("KEEP_ALIVE_URL")),
    }


@app.post("/api/channels/telegram")
async def api_configure_telegram(req: TelegramConfigRequest, user: dict = Depends(require_user)):
    update_env_vars({
        "TELEGRAM_BOT_TOKEN": req.bot_token.strip(),
        "TELEGRAM_ALLOWED_USERS": req.allowed_users.strip(),
    })
    if not req.bot_token.strip():
        await telegram_channel.stop()
        return {"status": "disabled", "telegram": telegram_channel.status()}
    res = await telegram_channel.start()
    return {"result": res, "telegram": telegram_channel.status()}


@app.post("/api/channels/whatsapp")
def api_configure_whatsapp(req: WhatsAppConfigRequest, user: dict = Depends(require_user)):
    updates = {
        "WHATSAPP_VERIFY_TOKEN": req.verify_token.strip() or "nova_verify_token",
        "WHATSAPP_ALLOWED_NUMBERS": req.allowed_numbers.strip(),
    }
    if req.access_token.strip():
        updates["WHATSAPP_ACCESS_TOKEN"] = req.access_token.strip()
    if req.phone_number_id.strip():
        updates["WHATSAPP_PHONE_NUMBER_ID"] = req.phone_number_id.strip()
    if req.twilio_account_sid.strip():
        updates["TWILIO_ACCOUNT_SID"] = req.twilio_account_sid.strip()
    if req.twilio_auth_token.strip():
        updates["TWILIO_AUTH_TOKEN"] = req.twilio_auth_token.strip()
    if req.twilio_whatsapp_number.strip():
        updates["TWILIO_WHATSAPP_NUMBER"] = req.twilio_whatsapp_number.strip()
    update_env_vars(updates)
    return {"status": "saved", "whatsapp": whatsapp_channel.status()}


@app.get("/webhook/whatsapp")
def whatsapp_meta_verify(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    expected = get_env("WHATSAPP_VERIFY_TOKEN", "nova_verify_token")
    if hub_mode == "subscribe" and hub_verify_token == expected and hub_challenge is not None:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@app.post("/webhook/whatsapp")
async def whatsapp_meta_incoming(request: Request):
    body = await request.json()
    return await whatsapp_channel.handle_meta_webhook(body)


@app.post("/webhook/whatsapp/twilio")
async def whatsapp_twilio_incoming(From: str = Form(""), Body: str = Form("")):
    twiml = await whatsapp_channel.handle_twilio_webhook(From, Body)
    return Response(content=twiml, media_type="application/xml")
