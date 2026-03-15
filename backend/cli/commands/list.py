"""task list command."""

from itertools import groupby

import typer

from cli import api_client

STATUS_ORDER = [
    "active",
    "todo",
    "waiting",
    "backlog",
    "done",
    "archive",
]


def _status_sort_key(task: dict) -> int:
    s = task["status"]
    if s in STATUS_ORDER:
        return STATUS_ORDER.index(s)
    return 99


def list_tasks(
    status: str = typer.Option(None, help="ステータスでフィルタ"),
) -> None:
    tasks = api_client.get_tasks(status)
    if not tasks:
        typer.echo("No tasks found.")
        return

    sorted_tasks = sorted(tasks, key=_status_sort_key)
    for st, group in groupby(sorted_tasks, key=lambda t: t["status"]):
        typer.echo(f"\n[{st.upper()}]")
        for task in group:
            priority = task["priority"]
            tags = ", ".join(task["tags"]) if task["tags"] else ""
            tag_str = f" ({tags})" if tags else ""
            typer.echo(f"  {task['id']}  {task['title']}  [{priority}]{tag_str}")
