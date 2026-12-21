import json
import re
from datetime import datetime
from typing import Any, Generator, Optional

import httpx
from google import genai

from config import (
    AGENT_NAME,
    DEFAULT_MODEL,
    DEFAULT_THINKING_LEVEL,
    GEMINI_API_KEY,
    THINKING_LEVELS,
    build_base_system_prompt,
)
from memory.db import (
    ensure_session,
    get_recent_messages,
    get_user_settings,
    list_facts_detailed,
    list_tasks,
    save_message,
    update_session,
)
from tools.builtin import (
    CURRENT_GEMINI_KEY,
    CURRENT_USER_ID,
    CUSTOM_TOOL_DECLARATIONS,
    TOOL_FUNCTIONS,
)


class Agent:
    FALLBACK_MODELS = [
        "gemini-4-hydrogen",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-4-neon",
    ]

    def __init__(self, api_key: Optional[str] = None):
        self.default_gemini_key = (api_key or GEMINI_API_KEY or "").strip()

    def _get_gemini_client(self, user_key: str = "") -> genai.Client:
        key = (user_key or self.default_gemini_key or "").strip()
        if not key:
            raise ValueError("חסר מפתח Gemini API. הוסף אותו באזור האישי או ב-.env")
        return genai.Client(
            api_key=key,
            http_options={"timeout": 45_000, "retry_options": {"attempts": 1}},
        )

    def _build_system_instruction(self, user_id: int, settings: dict, mode: Optional[str] = None) -> str:
        now = datetime.now().astimezone()
        base = build_base_system_prompt(
            agent_name=settings.get("agent_name") or AGENT_NAME,
            personality=settings.get("personality") or "direct",
            mode=mode or settings.get("default_mode") or "assistant",
            custom_instructions=settings.get("custom_instructions") or "",
        )
        sections = [
            base.strip(),
            f"זמן מקומי נוכחי: {now.strftime('%Y-%m-%d %H:%M')} ({now.strftime('%A')}).",
        ]

        facts = list_facts_detailed(user_id=user_id)
        if facts:
            grouped: dict[str, list[str]] = {}
            for f in facts:
                grouped.setdefault(f["category"], []).append(f"- {f['key']}: {f['value']}")
            lines = ["זיכרון אישי ארוך-טווח על המשתמש:"]
            for cat, items in grouped.items():
                lines.append(f"[{cat}]")
                lines.extend(items)
            sections.append("\n".join(lines))

        pending_tasks = list_tasks(status="pending", user_id=user_id)
        if pending_tasks:
            tlines = ["משימות פתוחות של המשתמש:"]
            for t in pending_tasks[:12]:
                due = f" (יעד: {t['due_date']})" if t.get("due_date") else ""
                tlines.append(f"- #{t['id']} [{t['priority']}] {t['title']}{due}")
            sections.append("\n".join(tlines))

        return "\n\n".join(sections)

    def _build_tools(self, enable_web_search: bool = True, enable_code_execution: bool = False) -> list[dict]:
        tools: list[dict] = []
        if enable_code_execution:
            tools.append({"type": "code_execution"})
        if enable_web_search:
            tools.extend(CUSTOM_TOOL_DECLARATIONS)
        else:
            tools.extend(t for t in CUSTOM_TOOL_DECLARATIONS if t["name"] not in ("web_search", "fetch_webpage"))
        return tools

    def _parse_args(self, raw_args: Any) -> dict:
        if isinstance(raw_args, dict):
            return raw_args
        if isinstance(raw_args, str):
            text = raw_args.strip()
            if not text:
                return {}
            try:
                parsed = json.loads(text)
                return parsed if isinstance(parsed, dict) else {}
            except json.JSONDecodeError:
                return {}
        return {}

    def _execute_tool(self, name: str, args: dict) -> Any:
        fn = TOOL_FUNCTIONS.get(name)
        if not fn:
            return {"error": f"Unknown tool: {name}"}
        try:
            return fn(**args)
        except TypeError as e:
            return {"error": f"Invalid arguments for {name}: {e}"}
        except Exception as e:
            return {"error": f"Tool {name} failed: {e}"}

    def _auto_title(self, message: str) -> str:
        clean = re.sub(r"\s+", " ", message).strip()
        if len(clean) <= 42:
            return clean or "שיחה חדשה"
        return clean[:40].rstrip() + "…"

    def _build_initial_input(
        self,
        session_id: str,
        user_message: str,
        attachment: Optional[dict] = None,
        include_history_fallback: bool = False,
    ) -> Any:
        text_prompt = user_message
        if include_history_fallback:
            history = get_recent_messages(session_id, limit=14)
            prior = history[:-1] if history and history[-1]["role"] == "user" else history
            if prior:
                transcript = "\n".join(
                    f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content'][:1200]}"
                    for m in prior
                )
                text_prompt = (
                    f"[הקשר משיחה קודמת]\n{transcript}\n\n"
                    f"[הודעה נוכחית של המשתמש]\n{user_message}"
                )

        if attachment and attachment.get("data") and attachment.get("mime_type"):
            mime = attachment["mime_type"]
            if mime.startswith("image/"):
                return [
                    {"type": "image", "mime_type": mime, "data": attachment["data"]},
                    {"type": "text", "text": text_prompt or "תאר ונתח את התמונה הזו."},
                ]
            if attachment.get("text_content"):
                fname = attachment.get("filename", "attached_file")
                return f"[קובץ מצורף: {fname}]\n```\n{attachment['text_content'][:15000]}\n```\n\n{text_prompt}"

        return text_prompt

    # --- Anthropic Claude BYOK Streaming ---

    def _stream_anthropic(
        self,
        session_id: str,
        user_id: int,
        model: str,
        api_key: str,
        system_instruction: str,
    ) -> Generator[dict, None, None]:
        if not api_key:
            yield {"type": "error", "message": "כדי להשתמש במודלי Claude, הזן מפתח Anthropic API באזור האישי (הגדרות → מפתחות API)."}
            return

        history = get_recent_messages(session_id, limit=20)
        messages = [
            {"role": "assistant" if m["role"] == "model" else "user", "content": m["content"]}
            for m in history
            if m.get("content")
        ]

        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 4096,
            "system": system_instruction,
            "messages": messages,
            "stream": True,
        }

        full_parts: list[str] = []
        try:
            with httpx.Client(timeout=90.0) as client:
                with client.stream("POST", "https://api.anthropic.com/v1/messages", headers=headers, json=payload) as resp:
                    if resp.status_code >= 400:
                        body = resp.read().decode("utf-8", errors="replace")
                        yield {"type": "error", "message": f"שגיאת Anthropic ({resp.status_code}): {body[:300]}"}
                        return
                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if not data_str or data_str == "[DONE]":
                            continue
                        try:
                            ev = json.loads(data_str)
                        except Exception:
                            continue
                        if ev.get("type") == "content_block_delta":
                            delta = ev.get("delta") or {}
                            if delta.get("type") == "text_delta" and delta.get("text"):
                                txt = delta["text"]
                                full_parts.append(txt)
                                yield {"type": "text", "text": txt}
        except Exception as e:
            yield {"type": "error", "message": f"שגיאת חיבור ל-Anthropic: {e}"}
            return

        final_text = "".join(full_parts).strip()
        save_message(session_id, "model", final_text, meta={"model": model, "provider": "anthropic"}, user_id=user_id)
        yield {"type": "done", "session_id": session_id, "model": model}

    # --- OpenAI BYOK Streaming ---

    def _stream_openai(
        self,
        session_id: str,
        user_id: int,
        model: str,
        api_key: str,
        system_instruction: str,
    ) -> Generator[dict, None, None]:
        if not api_key:
            yield {"type": "error", "message": "כדי להשתמש במודלי OpenAI, הזן מפתח OpenAI API באזור האישי (הגדרות → מפתחות API)."}
            return

        history = get_recent_messages(session_id, limit=20)
        messages = [{"role": "system", "content": system_instruction}] + [
            {"role": "assistant" if m["role"] == "model" else "user", "content": m["content"]}
            for m in history
            if m.get("content")
        ]

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {"model": model, "messages": messages, "stream": True}

        full_parts: list[str] = []
        try:
            with httpx.Client(timeout=90.0) as client:
                with client.stream("POST", "https://api.openai.com/v1/chat/completions", headers=headers, json=payload) as resp:
                    if resp.status_code >= 400:
                        body = resp.read().decode("utf-8", errors="replace")
                        yield {"type": "error", "message": f"שגיאת OpenAI ({resp.status_code}): {body[:300]}"}
                        return
                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if not data_str or data_str == "[DONE]":
                            continue
                        try:
                            ev = json.loads(data_str)
                        except Exception:
                            continue
                        choices = ev.get("choices") or []
                        if choices:
                            txt = (choices[0].get("delta") or {}).get("content")
                            if txt:
                                full_parts.append(txt)
                                yield {"type": "text", "text": txt}
        except Exception as e:
            yield {"type": "error", "message": f"שגיאת חיבור ל-OpenAI: {e}"}
            return

        final_text = "".join(full_parts).strip()
        save_message(session_id, "model", final_text, meta={"model": model, "provider": "openai"}, user_id=user_id)
        yield {"type": "done", "session_id": session_id, "model": model}

    # --- Main Unified Streaming Entry Point ---

    def stream_run(
        self,
        session_id: str,
        user_message: str,
        *,
        user_id: int = 1,
        model: Optional[str] = None,
        thinking_level: Optional[str] = None,
        mode: Optional[str] = None,
        enable_web_search: bool = True,
        enable_code_execution: bool = False,
        attachment: Optional[dict] = None,
        max_steps: int = 10,
    ) -> Generator[dict, None, None]:
        settings = get_user_settings(user_id)
        session = ensure_session(session_id, model=model or settings.get("default_model") or DEFAULT_MODEL, user_id=user_id)
        active_model = (model or session.get("model") or settings.get("default_model") or DEFAULT_MODEL).strip()
        active_thinking = (thinking_level or settings.get("default_thinking") or DEFAULT_THINKING_LEVEL).strip().lower()
        if active_thinking not in THINKING_LEVELS:
            active_thinking = DEFAULT_THINKING_LEVEL

        # Save user message
        user_meta = {}
        if attachment and attachment.get("filename"):
            user_meta["attachment"] = attachment["filename"]
        save_message(session_id, "user", user_message, meta=user_meta or None, user_id=user_id)

        if session.get("title") in ("שיחה חדשה", "New Chat", "") and user_message.strip():
            new_title = self._auto_title(user_message)
            update_session(session_id, title=new_title, model=active_model)
            yield {"type": "session_updated", "session_id": session_id, "title": new_title}
        elif session.get("model") != active_model:
            update_session(session_id, model=active_model)

        # Route Anthropic or OpenAI BYOK models
        if active_model.startswith("claude-"):
            sys_inst = self._build_system_instruction(user_id, settings, mode=mode)
            yield from self._stream_anthropic(session_id, user_id, active_model, settings.get("anthropic_api_key", ""), sys_inst)
            return

        if active_model.startswith(("gpt-", "o1", "o3")):
            sys_inst = self._build_system_instruction(user_id, settings, mode=mode)
            yield from self._stream_openai(session_id, user_id, active_model, settings.get("openai_api_key", ""), sys_inst)
            return

        # Google Gemini Interactions API with user-scoped tools
        uid_token = CURRENT_USER_ID.set(user_id)
        key_token = CURRENT_GEMINI_KEY.set(settings.get("gemini_api_key", ""))
        try:
            client = self._get_gemini_client(settings.get("gemini_api_key", ""))
            prev_id = session.get("last_interaction_id")
            current_input = self._build_initial_input(
                session_id,
                user_message,
                attachment=attachment,
                include_history_fallback=(prev_id is None),
            )

            tools = self._build_tools(enable_web_search=enable_web_search, enable_code_execution=enable_code_execution)
            gen_config: dict[str, Any] = {}
            if active_model.startswith("gemini-4") or active_model.startswith("gemini-3"):
                safe_thinking = active_thinking
                if active_model in ("gemini-4-hydrogen", "gemini-4-neon", "gemini-4-carbon") and safe_thinking == "minimal":
                    safe_thinking = "medium"
                gen_config["thinking_level"] = safe_thinking
                gen_config["thinking_summaries"] = "auto"

            accumulated_reply_parts: list[str] = []
            accumulated_thinking_parts: list[str] = []
            recorded_events: list[dict] = []
            media_items: list[dict] = []
            export_items: list[dict] = []
            last_usage: dict[str, Any] = {}
            current_interaction_id: Optional[str] = prev_id

            for step_idx in range(max_steps):
                sys_instruction = self._build_system_instruction(user_id, settings, mode=mode)
                kwargs: dict[str, Any] = {
                    "model": active_model,
                    "input": current_input,
                    "system_instruction": sys_instruction,
                    "tools": tools,
                    "stream": True,
                }
                if gen_config:
                    kwargs["generation_config"] = dict(gen_config)
                if current_interaction_id:
                    kwargs["previous_interaction_id"] = current_interaction_id

                stream = None
                candidate_models = [active_model] + [m for m in self.FALLBACK_MODELS if m != active_model]
                last_error = None

                for idx_m, try_model in enumerate(candidate_models):
                    kwargs["model"] = try_model
                    if idx_m > 0:
                        kwargs.pop("previous_interaction_id", None)
                        if step_idx == 0:
                            kwargs["input"] = self._build_initial_input(
                                session_id, user_message, attachment=attachment, include_history_fallback=True
                            )
                    try:
                        stream = client.interactions.create(**kwargs)
                        if try_model != active_model:
                            active_model = try_model
                            current_interaction_id = None
                            update_session(session_id, model=active_model, clear_interaction=True)
                            fb_ev = {
                                "type": "tool_start",
                                "tool": "model_fallback",
                                "label": f"⚡ עבר אוטומטית ל-{active_model} (עומס במודל הראשי)",
                            }
                            recorded_events.append(fb_ev)
                            yield fb_ev
                        break
                    except Exception as e:
                        last_error = e
                        err_str = str(e)
                        if "thinking level" in err_str.lower() or "thinking_level" in err_str.lower():
                            retry_cfg = dict(kwargs.get("generation_config") or {})
                            if retry_cfg.get("thinking_level") != "medium":
                                retry_cfg["thinking_level"] = "medium"
                                kwargs["generation_config"] = retry_cfg
                                try:
                                    stream = client.interactions.create(**kwargs)
                                    break
                                except Exception as e_med:
                                    last_error = e_med
                            # Final retry without explicit thinking_level
                            retry_cfg.pop("thinking_level", None)
                            kwargs["generation_config"] = retry_cfg
                            try:
                                stream = client.interactions.create(**kwargs)
                                break
                            except Exception as e_none:
                                last_error = e_none
                                continue
                        is_transient = any(
                            code in err_str
                            for code in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "high demand", "quota")
                        )
                        if is_transient:
                            continue
                        if current_interaction_id and step_idx == 0:
                            update_session(session_id, clear_interaction=True)
                            current_interaction_id = None
                            kwargs.pop("previous_interaction_id", None)
                            kwargs["input"] = self._build_initial_input(
                                session_id, user_message, attachment=attachment, include_history_fallback=True
                            )
                            try:
                                stream = client.interactions.create(**kwargs)
                                break
                            except Exception as e2:
                                last_error = e2
                                continue
                        break

                if stream is None:
                    yield {"type": "error", "message": f"שגיאת API: {last_error}"}
                    return

                turn_interaction_id: Optional[str] = None
                pending_calls: dict[int, dict[str, Any]] = {}
                completed_interaction = None

                try:
                    for event in stream:
                        ev_type = getattr(event, "event_type", "")
                        if ev_type == "interaction.created":
                            inter = getattr(event, "interaction", None)
                            if inter and getattr(inter, "id", None):
                                turn_interaction_id = inter.id
                        elif ev_type == "step.start":
                            step = getattr(event, "step", None)
                            idx = getattr(event, "index", 0)
                            stype = getattr(step, "type", "") if step else ""
                            if stype == "function_call":
                                pending_calls[idx] = {
                                    "id": getattr(step, "id", None),
                                    "name": getattr(step, "name", ""),
                                    "arguments": getattr(step, "arguments", None),
                                    "raw_args": "",
                                }
                            elif stype == "code_execution_call":
                                ev = {"type": "tool_start", "tool": "code_execution", "label": "🐍 מריץ קוד Python..."}
                                recorded_events.append(ev)
                                yield ev
                            elif stype == "thought":
                                yield {"type": "thinking_start"}
                        elif ev_type == "step.delta":
                            delta = getattr(event, "delta", None)
                            idx = getattr(event, "index", 0)
                            dtype = getattr(delta, "type", "") if delta else ""
                            if dtype == "text":
                                txt = getattr(delta, "text", "") or ""
                                if txt:
                                    accumulated_reply_parts.append(txt)
                                    yield {"type": "text", "text": txt}
                            elif dtype in ("thought", "thought_summary"):
                                content_obj = getattr(delta, "content", None)
                                t_txt = ""
                                if content_obj is not None and getattr(content_obj, "type", "") == "text":
                                    t_txt = getattr(content_obj, "text", "") or ""
                                if not t_txt:
                                    t_txt = getattr(delta, "text", None) or getattr(delta, "thought", None) or ""
                                if t_txt:
                                    accumulated_thinking_parts.append(t_txt)
                                    yield {"type": "thinking", "text": t_txt}
                            elif dtype == "arguments_delta":
                                chunk = getattr(delta, "arguments", "") or ""
                                if idx in pending_calls:
                                    pending_calls[idx]["raw_args"] += chunk
                        elif ev_type == "interaction.completed":
                            completed_interaction = getattr(event, "interaction", None)
                            if completed_interaction:
                                if getattr(completed_interaction, "id", None):
                                    turn_interaction_id = completed_interaction.id
                                usage = getattr(completed_interaction, "usage", None)
                                if usage:
                                    last_usage = {
                                        "total_tokens": getattr(usage, "total_tokens", None),
                                        "input_tokens": getattr(usage, "total_input_tokens", None),
                                        "output_tokens": getattr(usage, "total_output_tokens", None),
                                    }
                except Exception as e:
                    yield {"type": "error", "message": f"שגיאה בזרימת התגובה: {e}"}
                    return

                if turn_interaction_id:
                    current_interaction_id = turn_interaction_id
                    update_session(session_id, last_interaction_id=current_interaction_id)

                final_calls: list[dict[str, Any]] = []
                if completed_interaction and getattr(completed_interaction, "steps", None):
                    for s in completed_interaction.steps:
                        if getattr(s, "type", "") == "function_call":
                            final_calls.append({
                                "id": getattr(s, "id", None),
                                "name": getattr(s, "name", ""),
                                "args": self._parse_args(getattr(s, "arguments", None)),
                            })
                if not final_calls and pending_calls:
                    for idx in sorted(pending_calls.keys()):
                        c = pending_calls[idx]
                        final_calls.append({"id": c["id"], "name": c["name"], "args": self._parse_args(c["raw_args"] or c["arguments"])})

                if not final_calls:
                    final_text = "".join(accumulated_reply_parts).strip()
                    if not final_text and completed_interaction:
                        final_text = getattr(completed_interaction, "output_text", "") or ""
                        if final_text:
                            yield {"type": "text", "text": final_text}

                    if not final_text and step_idx > 0 and step_idx < max_steps - 1:
                        current_input = "סכם עבור המשתמש בצורה ברורה ותמציתית את המידע שאספת מהכלים."
                        continue

                    thinking_text = "".join(accumulated_thinking_parts).strip()
                    save_message(
                        session_id,
                        "model",
                        final_text,
                        meta={
                            "model": active_model,
                            "events": recorded_events,
                            "thinking": thinking_text,
                            "media": media_items,
                            "exports": export_items,
                            "usage": last_usage,
                        },
                        user_id=user_id,
                    )
                    yield {
                        "type": "done",
                        "session_id": session_id,
                        "model": active_model,
                        "usage": last_usage,
                        "events": recorded_events,
                        "thinking": thinking_text,
                        "media": media_items,
                        "exports": export_items,
                    }
                    return

                function_results = []
                for call in final_calls:
                    cname, cargs, cid = call["name"], call["args"], call["id"]
                    start_ev = {"type": "tool_start", "tool": cname, "args": cargs}
                    recorded_events.append(start_ev)
                    yield start_ev

                    result = self._execute_tool(cname, cargs)

                    if cname == "generate_image" and isinstance(result, dict) and result.get("image_url"):
                        m_item = {"url": result["image_url"], "prompt": result.get("prompt", ""), "filename": result.get("filename", "image.png")}
                        media_items.append(m_item)
                        yield {"type": "media", **m_item}
                    elif cname == "export_file" and isinstance(result, dict) and result.get("download_url"):
                        e_item = {"url": result["download_url"], "filename": result.get("filename", "export.txt")}
                        export_items.append(e_item)
                        yield {"type": "file_export", **e_item}
                    elif cname == "set_agent_name" and isinstance(result, dict) and result.get("agent_name"):
                        settings["agent_name"] = result["agent_name"]
                        yield {"type": "settings_updated", "agent_name": result["agent_name"]}

                    res_ev = {"type": "tool_result", "tool": cname, "result": result}
                    recorded_events.append(res_ev)
                    yield res_ev

                    function_results.append({
                        "type": "function_result",
                        "name": cname,
                        "call_id": cid,
                        "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, default=str)}]},
                    })

                current_input = function_results

            fallback = "הגעתי למגבלת צעדי החשיבה עבור בקשה זו. אפשר לנסות למקד את השאלה."
            save_message(session_id, "model", fallback, meta={"model": active_model, "events": recorded_events}, user_id=user_id)
            yield {"type": "text", "text": fallback}
            yield {"type": "done", "session_id": session_id, "model": active_model, "usage": last_usage}
        finally:
            CURRENT_USER_ID.reset(uid_token)
            CURRENT_GEMINI_KEY.reset(key_token)

    def run(
        self,
        session_id: str,
        user_message: str,
        *,
        user_id: int = 1,
        model: Optional[str] = None,
        thinking_level: Optional[str] = None,
        mode: Optional[str] = None,
        enable_web_search: bool = True,
        enable_code_execution: bool = False,
        attachment: Optional[dict] = None,
    ) -> str:
        chunks: list[str] = []
        for ev in self.stream_run(
            session_id,
            user_message,
            user_id=user_id,
            model=model,
            thinking_level=thinking_level,
            mode=mode,
            enable_web_search=enable_web_search,
            enable_code_execution=enable_code_execution,
            attachment=attachment,
        ):
            if ev["type"] == "text":
                chunks.append(ev["text"])
            elif ev["type"] == "error":
                return ev["message"]
        return "".join(chunks).strip()
