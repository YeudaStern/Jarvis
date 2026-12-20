import asyncio
import logging
from html import escape
from typing import Optional

import httpx

from config import get_env
from core.agent import Agent
from memory.db import ensure_session

logger = logging.getLogger("nova.whatsapp")


class WhatsAppChannel:
    """Supports both Meta WhatsApp Cloud API and Twilio WhatsApp Sandbox/Production."""

    def __init__(self, agent: Agent):
        self.agent = agent

    def _is_allowed(self, phone: str) -> bool:
        allowed_raw = get_env("WHATSAPP_ALLOWED_NUMBERS")
        if not allowed_raw:
            return True
        clean = phone.replace("whatsapp:", "").replace("+", "").strip()
        allowed = {x.replace("whatsapp:", "").replace("+", "").strip() for x in allowed_raw.split(",") if x.strip()}
        return clean in allowed

    def _session_id(self, phone: str) -> str:
        clean = phone.replace("whatsapp:", "").replace("+", "").strip()
        return f"wa-{clean}"

    # --- Meta WhatsApp Cloud API ---

    async def send_meta_message(self, to_phone: str, text: str) -> bool:
        token = get_env("WHATSAPP_ACCESS_TOKEN")
        phone_id = get_env("WHATSAPP_PHONE_NUMBER_ID")
        if not token or not phone_id:
            return False
        url = f"https://graph.facebook.com/v21.0/{phone_id}/messages"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "text",
            "text": {"body": text[:4000]},
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
            return True
        except Exception as e:
            logger.error("Meta WhatsApp send error: %s", e)
            return False

    async def handle_meta_webhook(self, body: dict) -> dict:
        entries = body.get("entry") or []
        processed = 0
        for entry in entries:
            for change in entry.get("changes") or []:
                value = change.get("value") or {}
                messages = value.get("messages") or []
                for msg in messages:
                    sender = msg.get("from", "")
                    if not sender or not self._is_allowed(sender):
                        continue
                    msg_type = msg.get("type")
                    if msg_type == "text":
                        text = (msg.get("text") or {}).get("body", "").strip()
                        if not text:
                            continue
                        sid = self._session_id(sender)
                        ensure_session(sid, title=f"WhatsApp ({sender})")
                        reply = await asyncio.to_thread(self.agent.run, sid, text)
                        await self.send_meta_message(sender, reply or "לא הצלחתי להפיק תשובה כרגע.")
                        processed += 1
        return {"status": "ok", "processed": processed}

    # --- Twilio WhatsApp Sandbox / Production ---

    async def send_twilio_message(self, to_phone: str, text: str) -> bool:
        sid = get_env("TWILIO_ACCOUNT_SID")
        token = get_env("TWILIO_AUTH_TOKEN")
        from_num = get_env("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886")
        if not sid or not token:
            return False
        to_fmt = to_phone if to_phone.startswith("whatsapp:") else f"whatsapp:+{to_phone.lstrip('+')}"
        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    url,
                    auth=(sid, token),
                    data={"From": from_num, "To": to_fmt, "Body": text[:1500]},
                )
                resp.raise_for_status()
            return True
        except Exception as e:
            logger.error("Twilio WhatsApp send error: %s", e)
            return False

    async def handle_twilio_webhook(self, from_number: str, body_text: str) -> str:
        """Handles incoming Twilio WhatsApp webhook and returns TwiML XML."""
        if not from_number or not self._is_allowed(from_number):
            return '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'

        text = (body_text or "").strip()
        if not text:
            return '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'

        sid = self._session_id(from_number)
        ensure_session(sid, title=f"WhatsApp ({from_number.replace('whatsapp:', '')})")
        reply = await asyncio.to_thread(self.agent.run, sid, text)
        safe_reply = escape((reply or "לא הצלחתי להפיק תשובה כרגע.")[:1550])
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            f"<Response><Message>{safe_reply}</Message></Response>"
        )

    def status(self) -> dict:
        meta_ok = bool(get_env("WHATSAPP_ACCESS_TOKEN") and get_env("WHATSAPP_PHONE_NUMBER_ID"))
        twilio_ok = bool(get_env("TWILIO_ACCOUNT_SID") and get_env("TWILIO_AUTH_TOKEN"))
        return {
            "meta_configured": meta_ok,
            "twilio_configured": twilio_ok,
            "verify_token": get_env("WHATSAPP_VERIFY_TOKEN", "nova_verify_token"),
            "meta_webhook_path": "/webhook/whatsapp",
            "twilio_webhook_path": "/webhook/whatsapp/twilio",
        }
