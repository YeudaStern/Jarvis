import base64
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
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
    THINKING_LEVELS,
    WORKSPACE_DIR,
    get_env,
    update_env_vars,
)
from core.agent import Agent
from core.scheduler import ReminderScheduler
from memory.db import (
    add_task,
    delete_fact,
    delete_note,
    delete_reminder,
    delete_session,
    delete_task,
    ensure_session,
    get_all_facts,
    get_recent_messages,
    init_db,
    list_facts_detailed,
    list_notes,
    list_reminders,
    list_sessions,
    list_tasks,
    save_fact,
    save_note,
    update_task_status,
)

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


@app.middleware("http")
async def optional_basic_auth(request: Request, call_next):
    """If APP_PASSWORD is set in env (recommended in cloud), protect the UI & API via HTTP Basic Auth."""
    password = get_env("APP_PASSWORD")
    path = request.url.path
    if not password or path in ("/health", "/webhook/whatsapp", "/webhook/whatsapp/twilio") or path.startswith("/sites/"):
        return await call_next(request)

    auth = request.headers.get("Authorization", "")
    if auth.startswith("Basic "):
        try:
            decoded = base64.b64decode(auth[6:]).decode("utf-8")
            _, provided_pw = decoded.split(":", 1)
            if provided_pw == password:
                return await call_next(request)
        except Exception:
            pass

    return Response(
        content="Authentication required",
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="Nova Personal Agent"'},
    )

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# --- Pydantic Models ---

class ChatRequest(BaseModel):
    session_id: str = "default"
    message: str
    model: Optional[str] = None
    thinking_level: Optional[str] = None
    enable_web_search: bool = True
    enable_code_execution: bool = False


class ChatResponse(BaseModel):
    reply: str
    session_id: str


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


# --- Frontend ---

@app.get("/")
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return {"status": "ok", "agent": AGENT_NAME, "docs": "/docs"}
    return FileResponse(str(index_file))


@app.get("/sites/{slug}", response_class=HTMLResponse)
def serve_generated_website(slug: str):
    safe = "".join(c for c in slug if c.isalnum() or c in ("-", "_"))
    site_file = Path(WORKSPACE_DIR).resolve() / "sites" / safe / "index.html"
    if not site_file.exists() or not site_file.is_file():
        raise HTTPException(status_code=404, detail="Website not found")
    return HTMLResponse(site_file.read_text(encoding="utf-8", errors="replace"))


# --- Health & Config ---

@app.get("/health")
def health():
    return {
        "status": "ok",
        "agent": AGENT_NAME,
        "default_model": DEFAULT_MODEL,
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
    }


# --- Chat ---

@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Empty message")
    reply = agent.run(
        req.session_id,
        req.message,
        model=req.model,
        thinking_level=req.thinking_level,
        enable_web_search=req.enable_web_search,
        enable_code_execution=req.enable_code_execution,
    )
    return ChatResponse(reply=reply, session_id=req.session_id)


@app.post("/api/chat/stream")
async def chat_stream(
    session_id: str = Form("default"),
    message: str = Form(""),
    model: str = Form(DEFAULT_MODEL),
    thinking_level: str = Form(DEFAULT_THINKING_LEVEL),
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

    def event_generator():
        for event in agent.stream_run(
            session_id,
            message,
            model=model,
            thinking_level=thinking_level,
            enable_web_search=enable_web_search,
            enable_code_execution=enable_code_execution,
            attachment=attachment,
        ):
            payload = json.dumps(event, ensure_ascii=False, default=str)
            yield f"data: {payload}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# --- Sessions ---

@app.get("/api/sessions")
def api_list_sessions():
    return {"sessions": list_sessions()}


@app.post("/api/sessions")
def api_create_session(req: CreateSessionRequest):
    session = ensure_session(None, title=req.title, model=req.model)
    return {"session": session}


@app.get("/api/sessions/{session_id}/messages")
def api_get_messages(session_id: str):
    return {"session_id": session_id, "messages": get_recent_messages(session_id, limit=100)}


@app.delete("/api/sessions/{session_id}")
def api_delete_session(session_id: str):
    ok = delete_session(session_id)
    return {"deleted": ok, "session_id": session_id}


# --- Memory (Facts) ---

@app.get("/memory")
def memory_legacy():
    return {"facts": get_all_facts()}


@app.get("/api/memory")
def api_list_memory():
    return {"facts": list_facts_detailed()}


@app.post("/api/memory")
def api_save_memory(req: FactRequest):
    if not req.key.strip() or not req.value.strip():
        raise HTTPException(status_code=400, detail="Key and value are required")
    msg = save_fact(req.key, req.value, category=req.category)
    return {"status": "ok", "message": msg, "facts": list_facts_detailed()}


@app.delete("/api/memory/{key}")
def api_delete_memory(key: str):
    msg = delete_fact(key)
    return {"status": "ok", "message": msg}


# --- Tasks ---

@app.get("/api/tasks")
def api_list_tasks(status: Optional[str] = None):
    return {"tasks": list_tasks(status=status)}


@app.post("/api/tasks")
def api_create_task(req: TaskRequest):
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    task = add_task(req.title, due_date=req.due_date, priority=req.priority, notes=req.notes)
    return {"task": task}


@app.patch("/api/tasks/{task_id}")
def api_update_task(task_id: int, req: TaskUpdateRequest):
    task = update_task_status(task_id, req.status)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"task": task}


@app.delete("/api/tasks/{task_id}")
def api_delete_task(task_id: int):
    return {"deleted": delete_task(task_id), "task_id": task_id}


# --- Notes ---

@app.get("/api/notes")
def api_list_notes(q: Optional[str] = None):
    return {"notes": list_notes(query=q)}


@app.post("/api/notes")
def api_create_note(req: NoteRequest):
    if not req.title.strip() or not req.content.strip():
        raise HTTPException(status_code=400, detail="Title and content are required")
    note = save_note(req.title, req.content, tags=req.tags)
    return {"note": note}


@app.delete("/api/notes/{note_id}")
def api_delete_note(note_id: int):
    return {"deleted": delete_note(note_id), "note_id": note_id}


# --- Reminders & Alerts ---

@app.get("/api/reminders")
def api_list_reminders():
    return {"reminders": list_reminders()}


@app.delete("/api/reminders/{reminder_id}")
def api_delete_reminder(reminder_id: int):
    return {"deleted": delete_reminder(reminder_id)}


@app.get("/api/alerts")
def api_pop_alerts():
    return {"alerts": scheduler.pop_alerts() if scheduler else []}


# --- Channels Management API ---

@app.get("/api/channels/status")
def api_channels_status():
    return {
        "telegram": telegram_channel.status() if telegram_channel else {},
        "whatsapp": whatsapp_channel.status() if whatsapp_channel else {},
        "scheduler_running": bool(scheduler and scheduler.scheduler.running),
    }


@app.post("/api/channels/telegram")
async def api_configure_telegram(req: TelegramConfigRequest):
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
def api_configure_whatsapp(req: WhatsAppConfigRequest):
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


# --- WhatsApp Webhooks ---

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
async def whatsapp_twilio_incoming(
    From: str = Form(""),
    Body: str = Form(""),
):
    twiml = await whatsapp_channel.handle_twilio_webhook(From, Body)
    return Response(content=twiml, media_type="application/xml")
