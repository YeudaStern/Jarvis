import asyncio
import base64
import logging
from typing import Optional

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from config import AGENT_NAME, get_env, update_env_vars
from core.agent import Agent
from memory.db import ensure_session, list_facts_detailed, list_notes, list_tasks

logger = logging.getLogger("nova.telegram")


class TelegramChannel:
    """Async Telegram bot running inside FastAPI's event loop via long polling (no public URL needed)."""

    def __init__(self, agent: Agent):
        self.agent = agent
        self.app: Optional[Application] = None
        self.running: bool = False
        self.bot_username: Optional[str] = None
        self.last_error: Optional[str] = None

    def _is_allowed(self, user_id: int) -> bool:
        allowed_raw = get_env("TELEGRAM_ALLOWED_USERS")
        if not allowed_raw:
            return True
        allowed = {x.strip() for x in allowed_raw.split(",") if x.strip()}
        return str(user_id) in allowed

    def _session_id(self, chat_id: int) -> str:
        return f"tg-{chat_id}"

    async def _cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_user or not self._is_allowed(update.effective_user.id):
            return
        chat_id = update.effective_chat.id
        if not get_env("TELEGRAM_DEFAULT_CHAT_ID"):
            update_env_vars({"TELEGRAM_DEFAULT_CHAT_ID": str(chat_id)})
        ensure_session(self._session_id(chat_id), title=f"Telegram ({update.effective_user.first_name})")
        await update.message.reply_text(
            f"היי {update.effective_user.first_name}! אני {AGENT_NAME}, הסוכן האישי שלך.\n"
            f"אפשר לכתוב לי הכל, לשלוח תמונות או קבצים, לבקש תזכורות ומשימות, או לחפש מידע ברשת.\n\n"
            f"פקודות שימושיות:\n"
            f"/memory - מה אני זוכר עליך\n"
            f"/tasks - המשימות הפתוחות שלך\n"
            f"/notes - הפתקים שלך\n"
            f"/new - התחל שיחה חדשה\n"
            f"/id - הצג את מזהה הטלגרם שלך"
        )

    async def _cmd_id(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_user:
            return
        await update.message.reply_text(
            f"User ID: `{update.effective_user.id}`\nChat ID: `{update.effective_chat.id}`",
            parse_mode="Markdown",
        )

    async def _cmd_memory(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_user or not self._is_allowed(update.effective_user.id):
            return
        facts = list_facts_detailed()
        if not facts:
            await update.message.reply_text("עדיין אין עובדות שמורות בזיכרון. ספר לי עליך!")
            return
        lines = ["🧠 *הזיכרון האישי שלי:*"]
        for f in facts:
            lines.append(f"• [{f['category']}] *{f['key']}*: {f['value']}")
        await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

    async def _cmd_tasks(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_user or not self._is_allowed(update.effective_user.id):
            return
        tasks = list_tasks(status="pending")
        if not tasks:
            await update.message.reply_text("✅ אין לך משימות פתוחות כרגע.")
            return
        lines = ["📋 *משימות פתוחות:*"]
        for t in tasks:
            due = f" ({t['due_date']})" if t.get("due_date") else ""
            lines.append(f"• #{t['id']} [{t['priority']}] {t['title']}{due}")
        await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

    async def _cmd_notes(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_user or not self._is_allowed(update.effective_user.id):
            return
        notes = list_notes(limit=10)
        if not notes:
            await update.message.reply_text("📝 אין פתקים שמורים עדיין.")
            return
        lines = ["📝 *פתקים אחרונים:*"]
        for n in notes:
            preview = n["content"][:100] + ("…" if len(n["content"]) > 100 else "")
            lines.append(f"• *{n['title']}*: {preview}")
        await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

    async def _cmd_new(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_user or not self._is_allowed(update.effective_user.id):
            return
        from memory.db import update_session
        sid = self._session_id(update.effective_chat.id)
        update_session(sid, clear_interaction=True)
        await update.message.reply_text("✨ התחלנו הקשר שיחה חדש (הזיכרון האישי והמשימות נשארים שמורים).")

    async def _handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message or not update.effective_user:
            return
        if not self._is_allowed(update.effective_user.id):
            await update.message.reply_text("אין הרשאה להשתמש בסוכן אישי זה.")
            return

        chat_id = update.effective_chat.id
        if not get_env("TELEGRAM_DEFAULT_CHAT_ID"):
            update_env_vars({"TELEGRAM_DEFAULT_CHAT_ID": str(chat_id)})

        sid = self._session_id(chat_id)
        ensure_session(sid, title=f"Telegram ({update.effective_user.first_name})")

        await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)

        text = update.message.text or update.message.caption or ""
        attachment = None

        # Handle photo attachments
        if update.message.photo:
            photo = update.message.photo[-1]
            tg_file = await context.bot.get_file(photo.file_id)
            raw = await tg_file.download_as_bytearray()
            attachment = {
                "filename": "telegram_photo.jpg",
                "mime_type": "image/jpeg",
                "data": base64.b64encode(bytes(raw)).decode("utf-8"),
            }
        elif update.message.document:
            doc = update.message.document
            if doc.file_size and doc.file_size <= 5 * 1024 * 1024:
                tg_file = await context.bot.get_file(doc.file_id)
                raw = bytes(await tg_file.download_as_bytearray())
                mime = doc.mime_type or "text/plain"
                if mime.startswith("image/"):
                    attachment = {
                        "filename": doc.file_name or "image",
                        "mime_type": mime,
                        "data": base64.b64encode(raw).decode("utf-8"),
                    }
                else:
                    attachment = {
                        "filename": doc.file_name or "document.txt",
                        "mime_type": mime,
                        "text_content": raw.decode("utf-8", errors="replace"),
                        "data": True,
                    }

        if not text.strip() and not attachment:
            return

        try:
            reply = await asyncio.to_thread(
                self.agent.run,
                sid,
                text,
                attachment=attachment,
            )
            reply = reply or "לא הצלחתי להפיק תשובה כרגע."
            # Telegram max message length is 4096 chars
            for i in range(0, len(reply), 4000):
                await update.message.reply_text(reply[i : i + 4000])
        except Exception as e:
            logger.exception("Telegram handler error")
            await update.message.reply_text(f"אירעה שגיאה: {e}")

    async def start(self) -> dict:
        token = get_env("TELEGRAM_BOT_TOKEN")
        if not token:
            self.running = False
            self.last_error = None
            return {"status": "disabled", "message": "TELEGRAM_BOT_TOKEN not set"}

        await self.stop()
        try:
            app = Application.builder().token(token).build()
            app.add_handler(CommandHandler("start", self._cmd_start))
            app.add_handler(CommandHandler("help", self._cmd_start))
            app.add_handler(CommandHandler("id", self._cmd_id))
            app.add_handler(CommandHandler("memory", self._cmd_memory))
            app.add_handler(CommandHandler("tasks", self._cmd_tasks))
            app.add_handler(CommandHandler("notes", self._cmd_notes))
            app.add_handler(CommandHandler("new", self._cmd_new))
            app.add_handler(
                MessageHandler(
                    (filters.TEXT | filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND,
                    self._handle_message,
                )
            )

            await app.initialize()
            me = await app.bot.get_me()
            self.bot_username = f"@{me.username}" if me.username else me.first_name
            await app.start()
            await app.updater.start_polling(drop_pending_updates=True)

            self.app = app
            self.running = True
            self.last_error = None
            logger.info("Telegram bot started as %s", self.bot_username)
            return {"status": "connected", "bot": self.bot_username}
        except Exception as e:
            self.running = False
            self.last_error = str(e)
            logger.error("Failed to start Telegram bot: %s", e)
            return {"status": "error", "message": str(e)}

    async def stop(self) -> None:
        if self.app:
            try:
                if self.app.updater and self.app.updater.running:
                    await self.app.updater.stop()
                await self.app.stop()
                await self.app.shutdown()
            except Exception:
                pass
        self.app = None
        self.running = False

    async def send_proactive(self, text: str, chat_id: Optional[str] = None) -> bool:
        target = chat_id or get_env("TELEGRAM_DEFAULT_CHAT_ID")
        if not self.running or not self.app or not target:
            return False
        try:
            await self.app.bot.send_message(chat_id=int(target), text=text)
            return True
        except Exception as e:
            logger.error("Failed to send proactive Telegram message: %s", e)
            return False

    def status(self) -> dict:
        return {
            "configured": bool(get_env("TELEGRAM_BOT_TOKEN")),
            "running": self.running,
            "bot_username": self.bot_username,
            "default_chat_id": get_env("TELEGRAM_DEFAULT_CHAT_ID") or None,
            "error": self.last_error,
        }
