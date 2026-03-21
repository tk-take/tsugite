"""タスク一覧表示コマンド。

タスクをステータスごとにグループ化して表示する。
"""

from itertools import groupby

import typer

from cli import api_client

# 表示時のステータス並び順
STATUS_ORDER = [
    "active",
    "todo",
    "waiting",
    "backlog",
    "done",
    "archive",
]


def _status_sort_key(task: dict) -> int:
    """ステータスの表示順序に基づくソートキーを返す。"""
    s = task["status"]
    if s in STATUS_ORDER:
        return STATUS_ORDER.index(s)
    # 未知のステータスは末尾に配置
    return 99


def list_tasks(
    status: str = typer.Option(None, help="ステータスでフィルタ"),
) -> None:
    """タスク一覧をステータス別にグループ化して表示する。"""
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
