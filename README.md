# Nova · Personal AI Agent

סוכן AI אישי מלא מבוסס **Gemini 4 Interactions API**, עם זיכרון אישי ארוך-טווח, ניהול משימות ופתקים, חיפוש חי בגוגל, קריאת קישורים, הרצת קוד, צירוף תמונות וקבצים, וממשק ווב מודרני בזמן אמת (Streaming).

## מה כלול
- **מנוע Gemini 4 מתקדם (`core/agent.py`)**: מעבר חי בין מודלים (`gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-3.5-flash-lite`), שליטה בעומק חשיבה (`thinking_level`), ו-Streaming מלא עם תצוגת כלים בזמן אמת.
- **זיכרון אישי (בסגנון Dot)**: שמירה אוטומטית של עובדות אישיות לפי קטגוריות, חיפוש חוצה-זיכרון, ניהול משימות (`tasks`) ופתקים (`notes`) ב-SQLite.
- **חיפוש חי וכלים (בסגנון Grok + Claude)**: חיפוש Google Search מובנה, קריאת דפי אינטרנט (`url_context` + `fetch_webpage`), הרצת קוד Python, מחשבון מדעי, ועבודה עם קבצים בתיקיית `workspace/`.
- **ממשק Web App מלא (`static/`)**: תמיכה מלאה בעברית (RTL), שיחות מרובות, סיידבר אינטראקטיבי לזיכרון/משימות/פתקים, צירוף תמונות וקבצים, ורינדור Markdown + קוד.
- **ממשק טרמינל משודרג (`cli.py`)**: צ'אט Streaming מעוצב עם `rich` ופקודות `/memory`, `/tasks`, `/notes`, `/model`, `/web`, `/new`.

## הפעלה מהירה

### 1. הפעלת ממשק הווב (מומלץ)
```powershell
.\venv\Scripts\uvicorn.exe main:app --reload --port 8000
```
לאחר מכן פתחו בדפדפן: **http://127.0.0.1:8000**

### 2. הפעלת צ'אט בטרמינל
```powershell
.\venv\Scripts\python.exe cli.py
```

## מבנה הפרויקט
- `config.py` — הגדרות מודלים, מפתחות והנחיית אישיות.
- `core/agent.py` — מנוע הסוכן (Gemini 4 Interactions API, Streaming, Tool Loop).
- `memory/db.py` — שכבת SQLite לשיחות, עובדות אישיות, משימות ופתקים.
- `tools/builtin.py` — סט הכלים של הסוכן (זיכרון, משימות, פתקים, מחשבון, רשת, קבצי workspace).
- `main.py` — שרת FastAPI (SSE streaming + REST API + הגשת ממשק הווב).
- `static/` — ממשק המשתמש (`index.html`, `style.css`, `app.js`).
- `cli.py` — ממשק טרמינל עשיר עם פקודות סלאש.
