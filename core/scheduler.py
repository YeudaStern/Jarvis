import logging
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from channels.telegram_bot import TelegramChannel
from channels.whatsapp import WhatsAppChannel
from config import get_env
from memory.db import get_due_reminders, mark_reminder_sent

logger = logging.getLogger("nova.scheduler")


class ReminderScheduler:
    """Checks SQLite reminders every 15s and pushes due alerts to Telegram, WhatsApp & Web."""

    def __init__(
        self,
        telegram_channel: Optional[TelegramChannel] = None,
        whatsapp_channel: Optional[WhatsAppChannel] = None,
    ):
        self.telegram = telegram_channel
        self.whatsapp = whatsapp_channel
        self.scheduler = AsyncIOScheduler()
        self.recent_alerts: list[dict] = []

    async def _send_whatsapp_alert(self, text: str) -> None:
        if not self.whatsapp:
            return
        allowed = [x.strip() for x in get_env("WHATSAPP_ALLOWED_NUMBERS").split(",") if x.strip()]
        if not allowed:
            return
        target = allowed[0]
        if get_env("WHATSAPP_ACCESS_TOKEN") and get_env("WHATSAPP_PHONE_NUMBER_ID"):
            await self.whatsapp.send_meta_message(target, text)
        elif get_env("TWILIO_ACCOUNT_SID") and get_env("TWILIO_AUTH_TOKEN"):
            await self.whatsapp.send_twilio_message(target, text)

    async def _check_reminders(self) -> None:
        due = get_due_reminders()
        for rem in due:
            text = f"⏰ תזכורת מ-Jarvis:\n{rem['message']}"
            if self.telegram and self.telegram.running:
                await self.telegram.send_proactive(text)
            await self._send_whatsapp_alert(text)
            self.recent_alerts.append({"id": rem["id"], "message": rem["message"], "run_at": rem["run_at"]})
            if len(self.recent_alerts) > 20:
                self.recent_alerts = self.recent_alerts[-20:]
            mark_reminder_sent(rem["id"])
            logger.info("Triggered reminder #%s: %s", rem["id"], rem["message"])

    def start(self) -> None:
        if not self.scheduler.running:
            self.scheduler.add_job(self._check_reminders, "interval", seconds=15, id="check_reminders", replace_existing=True)
            self.scheduler.start()

    def stop(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def pop_alerts(self) -> list[dict]:
        alerts = list(self.recent_alerts)
        self.recent_alerts.clear()
        return alerts
