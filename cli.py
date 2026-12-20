import sys
import uuid

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from config import AGENT_NAME, AVAILABLE_MODELS, DEFAULT_MODEL, DEFAULT_THINKING_LEVEL
from core.agent import Agent
from memory.db import (
    ensure_session,
    init_db,
    list_facts_detailed,
    list_notes,
    list_tasks,
)

console = Console()


def show_help():
    console.print(
        Panel(
            "/new       - שיחה חדשה\n"
            "/memory    - הצג עובדות שמורות בזיכרון\n"
            "/tasks     - הצג משימות פתוחות\n"
            "/notes     - הצג פתקים שמורים\n"
            "/model     - החלף מודל (למשל: /model gemini-4-neon)\n"
            "/web       - הפעל/כבה חיפוש באינטרנט\n"
            "/exit      - יציאה",
            title="פקודות זמינות",
            border_style="cyan",
        )
    )


def main():
    init_db()
    agent = Agent()
    session_id = f"cli-{str(uuid.uuid4())[:6]}"
    ensure_session(session_id, title="CLI Chat", model=DEFAULT_MODEL)

    current_model = DEFAULT_MODEL
    web_search = True

    console.print(
        Panel.fit(
            f"[bold magenta]{AGENT_NAME}[/bold magenta] מוכן לפעולה!\n"
            f"מודל: [cyan]{current_model}[/cyan] · חיפוש ברשת: [green]פעיל[/green]\n"
            f"הקלד [bold]/help[/bold] לפקודות או [bold]/exit[/bold] ליציאה.",
            border_style="magenta",
        )
    )

    while True:
        try:
            user_input = console.input("\n[bold cyan]You:[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\nלהתראות!")
            break

        if not user_input:
            continue

        if user_input.lower() in ("exit", "quit", "/exit", "/quit"):
            console.print("להתראות!")
            break

        if user_input == "/help":
            show_help()
            continue

        if user_input == "/new":
            session_id = f"cli-{str(uuid.uuid4())[:6]}"
            ensure_session(session_id, title="CLI Chat", model=current_model)
            console.print("[green]נפתחה שיחה חדשה.[/green]")
            continue

        if user_input == "/web":
            web_search = not web_search
            console.print(f"חיפוש ברשת: {'[green]פעיל[/green]' if web_search else '[red]כבוי[/red]'}")
            continue

        if user_input.startswith("/model"):
            parts = user_input.split(maxsplit=1)
            if len(parts) == 1:
                console.print("מודלים זמינים:")
                for m in AVAILABLE_MODELS:
                    mark = " ← פעיל" if m["id"] == current_model else ""
                    console.print(f"  • [cyan]{m['id']}[/cyan] ({m['badge']}){mark}")
            else:
                current_model = parts[1].strip()
                console.print(f"המודל שונה ל-[cyan]{current_model}[/cyan]")
            continue

        if user_input == "/memory":
            facts = list_facts_detailed()
            if not facts:
                console.print("[dim]אין עובדות שמורות עדיין.[/dim]")
            else:
                table = Table(title="זיכרון אישי")
                table.add_column("קטגוריה", style="cyan")
                table.add_column("מפתח", style="bold")
                table.add_column("ערך")
                for f in facts:
                    table.add_row(f["category"], f["key"], f["value"])
                console.print(table)
            continue

        if user_input == "/tasks":
            tasks = list_tasks()
            if not tasks:
                console.print("[dim]אין משימות.[/dim]")
            else:
                table = Table(title="משימות")
                table.add_column("#", style="dim")
                table.add_column("סטטוס")
                table.add_column("עדיפות")
                table.add_column("משימה")
                table.add_column("יעד")
                for t in tasks:
                    st = "✅" if t["status"] == "done" else "⬜"
                    table.add_row(str(t["id"]), st, t["priority"], t["title"], t.get("due_date", ""))
                console.print(table)
            continue

        if user_input == "/notes":
            notes = list_notes()
            if not notes:
                console.print("[dim]אין פתקים.[/dim]")
            else:
                for n in notes:
                    console.print(Panel(n["content"], title=f"#{n['id']} {n['title']}", border_style="blue"))
            continue

        console.print(f"\n[bold magenta]{AGENT_NAME}:[/bold magenta] ", end="")
        full_reply = []
        for ev in agent.stream_run(
            session_id,
            user_input,
            model=current_model,
            thinking_level=DEFAULT_THINKING_LEVEL,
            enable_web_search=web_search,
        ):
            etype = ev.get("type")
            if etype == "tool_start":
                console.print(f"\n[dim]  ↳ מפעיל כלי: {ev.get('tool')}[/dim]", end="")
            elif etype == "tool_info" and ev.get("queries"):
                console.print(f"\n[dim]  ↳ חיפוש: {', '.join(ev['queries'])}[/dim]", end="")
            elif etype == "text":
                if not full_reply:
                    console.print()
                chunk = ev.get("text", "")
                full_reply.append(chunk)
                sys.stdout.write(chunk)
                sys.stdout.flush()
            elif etype == "error":
                console.print(f"\n[bold red]{ev.get('message')}[/bold red]")

        console.print()


if __name__ == "__main__":
    main()
