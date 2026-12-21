import os
from pathlib import Path
from dotenv import load_dotenv

ENV_PATH = Path(__file__).parent / ".env"
load_dotenv(ENV_PATH)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
AGENT_NAME = os.getenv("AGENT_NAME", "Jarvis").strip() or "Jarvis"
DB_PATH = os.getenv("DB_PATH", "memory/agent_memory.db").strip()
WORKSPACE_DIR = os.getenv("WORKSPACE_DIR", "workspace").strip()

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gemini-4-hydrogen").strip()
DEFAULT_THINKING_LEVEL = os.getenv("DEFAULT_THINKING_LEVEL", "medium").strip()


def get_env(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


def update_env_vars(updates: dict[str, str]) -> None:
    """Persist updated key=value pairs into .env and os.environ."""
    lines: list[str] = []
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    remaining = {k: str(v).strip() for k, v in updates.items() if v is not None}
    new_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue
        k = line.split("=", 1)[0].strip()
        if k in remaining:
            val = remaining.pop(k)
            new_lines.append(f"{k}={val}")
            os.environ[k] = val
        else:
            new_lines.append(line)

    for k, val in remaining.items():
        new_lines.append(f"{k}={val}")
        os.environ[k] = val

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


AVAILABLE_MODELS = [
    # Google Gemini
    {
        "id": "gemini-4-hydrogen",
        "provider": "google",
        "name": "Gemini 4 Hydrogen",
        "badge": "Fast & Balanced",
        "description": "מהיר, חד ומאוזן לשיחות יומיומיות וכלים",
    },
    {
        "id": "gemini-4-neon",
        "provider": "google",
        "name": "Gemini 4 Neon",
        "badge": "Smart",
        "description": "חשיבה עמוקה ואינטליגנציה גבוהה",
    },
    {
        "id": "gemini-4-carbon",
        "provider": "google",
        "name": "Gemini 4 Carbon",
        "badge": "Frontier",
        "description": "המודל החזק ביותר לניתוח, תכנות ומחקר",
    },
    {
        "id": "gemini-3.5-flash-lite",
        "provider": "google",
        "name": "Gemini 3.5 Flash-Lite",
        "badge": "Ultra-Fast",
        "description": "תגובה מיידית וקלה במיוחד",
    },
    # Anthropic Claude (BYOK)
    {
        "id": "claude-sonnet-4-20250514",
        "provider": "anthropic",
        "name": "Claude Sonnet 4",
        "badge": "Anthropic BYOK",
        "description": "דורש מפתח Anthropic באזור האישי",
    },
    {
        "id": "claude-3-5-haiku-latest",
        "provider": "anthropic",
        "name": "Claude 3.5 Haiku",
        "badge": "Anthropic Fast",
        "description": "מהיר וחד, דורש מפתח Anthropic",
    },
    # OpenAI (BYOK)
    {
        "id": "gpt-4.1",
        "provider": "openai",
        "name": "GPT-4.1",
        "badge": "OpenAI BYOK",
        "description": "דורש מפתח OpenAI באזור האישי",
    },
    {
        "id": "gpt-4o-mini",
        "provider": "openai",
        "name": "GPT-4o Mini",
        "badge": "OpenAI Fast",
        "description": "מהיר וחסכוני, דורש מפתח OpenAI",
    },
]

THINKING_LEVELS = ["minimal", "low", "medium", "high"]

PERSONALITY_PROMPTS = {
    "direct": "היה ישיר, חד, ברור ופרקטי, בלי חנופה ובלי הקדמות מיותרות.",
    "warm": "היה חם, אמפתי, קשוב ואישי כמו חבר חכם ויועץ צמוד (בסגנון Dot).",
    "grok": "היה חד, שנון, עם הומור עוקצני קל וישירות בלתי מתפשרת (בסגנון Grok).",
    "muse": "היה יצירתי, אסטרטגי, מעורר השראה וחושב מחוץ לקופסה עם רעיונות מקוריים וויזואליים (בסגנון Meta Muse).",
    "academic": "היה מסודר, מעמיק, מדויק ואנליטי עם הסברים ברורים ודוגמאות מובנות.",
}

WORK_MODES = {
    "assistant": {
        "label": "עוזר אישי",
        "icon": "✦",
        "prompt": "אתה במצב עוזר אישי: נהל זיכרון, משימות, תזכורות, מידע עדכני והחלטות יומיומיות.",
    },
    "coder": {
        "label": "מתכנת בכיר",
        "icon": "💻",
        "prompt": "אתה במצב מתכנת בכיר: כתוב קוד נקי, מודרני ומוכן לייצור עם הסברים מדויקים וארכיטקטורה חכמה.",
    },
    "designer": {
        "label": "מעצב אתרים",
        "icon": "🎨",
        "prompt": "אתה במצב מעצב אתרים וקריאייטיב: בנה אתרים מעוצבים ומרהיבים עם create_website ותמונות עם generate_image.",
    },
    "research": {
        "label": "מחקר ולימודים",
        "icon": "🔬",
        "prompt": "אתה במצב מחקר ולימודים: חפש מקורות עדכניים עם web_search, הצלב נתונים וסכם בצורה מובנית ומעמיקה.",
    },
    "creative": {
        "label": "סטודיו Muse",
        "icon": "✨",
        "prompt": "אתה במצב סטודיו יצירתי (Muse): פתח רעיונות, קמפיינים, תסריטים, עיצובים ותמונות מקוריות עם ראש יצירתי פתוח.",
    },
}


def build_base_system_prompt(agent_name: str, personality: str = "direct", mode: str = "assistant", custom_instructions: str = "") -> str:
    p_text = PERSONALITY_PROMPTS.get(personality, PERSONALITY_PROMPTS["direct"])
    m_info = WORK_MODES.get(mode, WORK_MODES["assistant"])
    extra = f"\nהנחיות אישיות של המשתמש:\n{custom_instructions.strip()}" if (custom_instructions or "").strip() else ""
    return f"""אתה {agent_name}, סוכן AI אישי מתקדם (משלב את הטוב מ-Claude, Dot, Grok ו-Meta Muse).

סגנון ואישיות:
- דבר בטבעיות בשפה של המשתמש (עברית או אנגלית).
- אל תשתמש במקפים ארוכים (em-dash / —) בתשובות שלך; השתמש בפסיקים, נקודותיים או משפטים קצרים.
- {p_text}
- {m_info['prompt']}

יכולות וכלים:
- שמור עובדות אישיות מתמשכות אוטומטית עם `remember_fact`.
- אם המשתמש מבקש לשנות את השם שלך ("תקרא לעצמך...", "השם שלך מעכשיו..."), הפעל מיד את `set_agent_name` כדי לשמור את השם החדש שלך בזיכרון ובהגדרות.
- נהל משימות עם `add_task` / `list_tasks` / `complete_task`, ותזכורות מתוזמנות עם `schedule_reminder`.
- שמור פתקים עם `save_note` וחפש מידע עדכני ברשת עם `web_search` ו-`fetch_webpage`.
- לבניית אתר מעוצב וחי השתמש ב-`create_website` ותן למשתמש את הקישור `/sites/<slug>`.
- ליצירת תמונות השתמש ב-`generate_image`, והיא תוצג ישירות בצ'אט עם כפתור הורדה.
- לייצוא קובץ להורדה (למשל CSV, JSON, Markdown, Python, HTML, TXT) השתמש ב-`export_file` ותן למשתמש את קישור ההורדה `/api/exports/<filename>`.
{extra}
"""
