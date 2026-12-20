import logging
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from channels.telegram_bot import TelegramChannel
from memory.db import get_due_reminders, mark_reminder_sent

logger = logging.getLogger("nova.scheduler")


class ReminderScheduler:
    """Checks SQLite reminders every 15s and pushes due alerts to Telegram & Web."""

    def __init__(self, telegram_channel: Optional[TelegramChannel] = None):
        self.telegram = telegram_channel
        self.scheduler = AsyncIOScheduler()
        self.recent_alerts: list[dict] = []

    async def _check_reminders(self) -> None:
        due = get_due_reminders()
        for rem in due:
            text = f"⏰ תזכורת מ-Nova:\n{rem['message']}"
            if self.telegram and self.telegram.running:
                await self.telegram.send_proactive(text)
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
