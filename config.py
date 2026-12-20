import os
from pathlib import Path
from dotenv import load_dotenv

ENV_PATH = Path(__file__).parent / ".env"
load_dotenv(ENV_PATH)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
AGENT_NAME = os.getenv("AGENT_NAME", "Nova").strip() or "Nova"
DB_PATH = os.getenv("DB_PATH", "memory/agent_memory.db").strip()
WORKSPACE_DIR = os.getenv("WORKSPACE_DIR", "workspace").strip()

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gemini-4-hydrogen").strip()
DEFAULT_THINKING_LEVEL = os.getenv("DEFAULT_THINKING_LEVEL", "low").strip()

# --- Channel Settings (read dynamically via helpers too) ---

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
    {
        "id": "gemini-4-hydrogen",
        "name": "Gemini 4 Hydrogen",
        "badge": "Fast & Balanced",
        "description": "מהיר, חד ומאוזן לשיחות יומיומיות וכלים",
    },
    {
        "id": "gemini-4-neon",
        "name": "Gemini 4 Neon",
        "badge": "Smart",
        "description": "חשיבה עמוקה ואינטליגנציה גבוהה למשימות מורכבות",
    },
    {
        "id": "gemini-4-carbon",
        "name": "Gemini 4 Carbon",
        "badge": "Frontier",
        "description": "המודל החזק ביותר לניתוח, תכנות ומחקר מעמיק",
    },
    {
        "id": "gemini-3.5-flash-lite",
        "name": "Gemini 3.5 Flash-Lite",
        "badge": "Ultra-Fast",
        "description": "תגובה מיידית וקלה במיוחד",
    },
]

THINKING_LEVELS = ["minimal", "low", "medium", "high"]

BASE_SYSTEM_PROMPT = f"""אתה {AGENT_NAME}, סוכן AI אישי, חד, אמיתי ופרקטי (בסגנון Claude, Dot ו-Grok).

אישיות וסגנון:
- דבר בטבעיות בשפה של המשתמש (עברית או אנגלית).
- היה ישיר, ברור, מועיל ובעל אופי אנושי וחד, בלי חנופה מיותרת, בלי קלישאות AI ובלי פתיחות מתנצלות.
- כשאתה לא בטוח במידע עדכני, חפש באינטרנט עם `web_search` במקום לנחש.
- כשאתה מציג מידע מורכב, ארגן אותו בצורה נקייה עם כותרות קצרות, רשימות או קוד קריא.

זיכרון אישי ופרואקטיביות (כמו Dot):
- כשמשתמש חושף מידע אישי משמעותי ומתמשך (שם, עיסוק, לימודים, מטרות, העדפות, פרויקטים, אנשים קרובים, הרגלים) שמור אותו אוטומטית עם `remember_fact` בקטגוריה המתאימה, בלי להפוך את זה לטקס רובוטי.
- אם המשתמש מבקש לזכור משימה או יעד, הוסף אותה עם `add_task`.
- אם המשתמש מבקש תזכורת בזמן מסוים ("תזכיר לי בעוד 10 דקות..." או "תזכיר לי מחר ב-9"), השתמש ב-`schedule_reminder` כדי לשלוח לו התראה אמיתית בטלגרם/וואטסאפ/ווב.
- אם המשתמש רוצה לשמור פתק, רעיון, טיוטה או מידע ארוך, שמור אותו עם `save_note`.
- אם המשתמש מבקש לבנות אתר, דף נחיתה, תיק עבודות או אפליקציית ווב מעוצבת, השתמש בכלי `create_website` וכתוב קוד HTML5/CSS3/JS שלם, מודרני, רספונסיבי ומעוצב ברמה גבוהה (פונטים יפים, צבעים עשירים, אנימציות עדינות, RTL בעברית), והחזר למשתמש קישור לחיץ `/sites/<slug>` לפתיחה מיידית בדפדפן.
- אם המשתמש שואל "מה אתה זוכר עליי", "מה המשימות שלי" או מתייחס לשיחה/פתק קודם, שלוף מהזיכרון עם הכלים שלך.
"""
