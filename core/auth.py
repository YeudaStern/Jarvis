import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional

from fastapi import Request, Response

from config import get_env
from memory.db import get_user_by_id

COOKIE_NAME = "jarvis_session"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 days


def _secret_key() -> bytes:
    raw = get_env("AUTH_SECRET") or get_env("GEMINI_API_KEY") or "jarvis-local-dev-secret-change-me"
    return hashlib.sha256(raw.encode("utf-8")).digest()


def create_session_token(user_id: int, username: str) -> str:
    payload = {
        "uid": user_id,
        "u": username,
        "exp": int(time.time()) + COOKIE_MAX_AGE,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = hmac.new(_secret_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str) -> Optional[dict]:
    if not token or "." not in token:
        return None
    try:
        b64, sig = token.rsplit(".", 1)
        expected = hmac.new(_secret_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        data = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


def set_auth_cookie(request: Request, response: Response, user_id: int, username: str, remember: bool = True) -> str:
    token = create_session_token(user_id, username)
    is_https = (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
        or bool(os.getenv("RENDER_EXTERNAL_URL"))
    )
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=COOKIE_MAX_AGE if remember else None,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )
    return token


def clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(key=COOKIE_NAME, path="/")


def get_current_user(request: Request) -> Optional[dict]:
    # 1. Check HttpOnly cookie
    token = request.cookies.get(COOKIE_NAME)
    # 2. Fallback to Authorization: Bearer <token> (for mobile webviews / strict cookie browsers)
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
    if not token:
        return None
    data = verify_session_token(token)
    if not data:
        return None
    return get_user_by_id(int(data["uid"]))
