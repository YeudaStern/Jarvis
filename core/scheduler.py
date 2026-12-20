import logging
from datetime import datetime
from typing import Optional

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from channels.telegram_bot import TelegramChannel
from channels.whatsapp import WhatsAppChannel
from config import get_env
from memory.db import (
    _get_conn,
    get_due_reminders,
    list_tasks,
    mark_reminder_sent,
)

logger = logging.getLogger("nova.scheduler")


class ReminderScheduler:
    """Handles timed reminders, Render Keep-Alive self-ping, and Daily Briefings."""

    def __init__(
        self,
        telegram_channel: Optional[TelegramChannel] = None,
        whatsapp_channel: Optional[WhatsAppChannel] = None,
    ):
        self.telegram = telegram_channel
        self.whatsapp = whatsapp_channel
        self.scheduler = AsyncIOScheduler()
        self.alerts_by_user: dict[int, list[dict]] = {}
        self._briefing_sent_date: dict[int, str] = {}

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
            uid = int(rem.get("user_id") or 1)
            text = f"⏰ תזכורת מ-Jarvis:\n{rem['message']}"
            if self.telegram and self.telegram.running:
                await self.telegram.send_proactive(text)
            await self._send_whatsapp_alert(text)
            self.alerts_by_user.setdefault(uid, []).append(
                {"id": rem["id"], "message": rem["message"], "run_at": rem["run_at"]}
            )
            mark_reminder_sent(rem["id"])
            logger.info("Triggered reminder #%s for user %s", rem["id"], uid)

    async def _keep_alive_ping(self) -> None:
        """Self-ping Render/cloud external URL every 9 minutes so free tier stays awake."""
        url = get_env("RENDER_EXTERNAL_URL") or get_env("KEEP_ALIVE_URL")
        if not url:
            return
        target = url.rstrip("/") + "/health"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.get(target)
                logger.debug("Keep-alive ping %s -> %s", target, r.status_code)
        except Exception as e:
            logger.debug("Keep-alive ping failed: %s", e)

    async def _check_daily_briefing(self) -> None:
        now = datetime.now()
        hhmm = now.strftime("%H:%M")
        today = now.strftime("%Y-%m-%d")
        try:
            with _get_conn() as conn:
                rows = conn.execute(
                    "SELECT user_id, agent_name, daily_briefing_hour FROM user_settings WHERE daily_briefing_enabled = 1"
                ).fetchall()
            for r in rows:
                uid = int(r["user_id"])
                if r["daily_briefing_hour"] == hhmm and self._briefing_sent_date.get(uid) != today:
                    self._briefing_sent_date[uid] = today
                    tasks = list_tasks(status="pending", user_id=uid)
                    lines = [f"☀️ בוקר טוב! תדרוך יומי מ-{r['agent_name']}:"]
                    if tasks:
                        lines.append(f"יש לך {len(tasks)} משימות פתוחות:")
                        for t in tasks[:6]:
                            lines.append(f"• {t['title']}")
                    else:
                        lines.append("אין לך משימות פתוחות היום — יום נקי!")
                    msg = "\n".join(lines)
                    if self.telegram and self.telegram.running:
                        await self.telegram.send_proactive(msg)
                    await self._send_whatsapp_alert(msg)
                    self.alerts_by_user.setdefault(uid, []).append({"id": 0, "message": msg, "run_at": now.isoformat()})
        except Exception as e:
            logger.debug("Daily briefing check error: %s", e)

    def start(self) -> None:
        if not self.scheduler.running:
            self.scheduler.add_job(self._check_reminders, "interval", seconds=15, id="check_reminders", replace_existing=True)
            self.scheduler.add_job(self._keep_alive_ping, "interval", minutes=9, id="keep_alive", replace_existing=True)
            self.scheduler.add_job(self._check_daily_briefing, "interval", seconds=55, id="daily_briefing", replace_existing=True)
            self.scheduler.start()

    def stop(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def pop_alerts(self, user_id: int = 1) -> list[dict]:
        alerts = list(self.alerts_by_user.get(user_id, []))
        self.alerts_by_user[user_id] = []
        return alerts
