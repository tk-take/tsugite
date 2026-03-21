"""タスクステータスサマリコマンド。

全タスクのステータス別件数を集計して表示する。
"""

from collections import Counter

import typer

from cli import api_client


def status() -> None:
    """タスクのステータス別件数サマリを表示する。"""
    tasks = api_client.get_tasks()
    if not tasks:
        typer.echo("No tasks found.")
        return

    counts = Counter(t["status"] for t in tasks)
    typer.echo(f"Total: {len(tasks)}")
    for st in ["active", "todo", "waiting", "backlog", "done", "archive"]:
        if counts[st]:
            typer.echo(f"  {st}: {counts[st]}")
