"""タスクディスパッチコマンド。

タスクに対してClaude Codeセッションを起動する。
タスクIDが省略された場合はfzfでインタラクティブに選択する。
"""

import shutil
import subprocess

import typer

from cli import api_client


def _select_with_fzf(tasks: list[dict]) -> str:
    """fzfでタスクをインタラクティブ選択する。fzf未インストール時は番号選択にフォールバック。"""
    lines = [f"{t['id']}  {t['title']}" for t in tasks]
    input_text = "\n".join(lines)

    if shutil.which("fzf"):
        result = subprocess.run(
            ["fzf"],
            input=input_text,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            typer.echo("Selection cancelled.")
            raise typer.Exit()
        selected = result.stdout.strip()
        # fzfの出力行の先頭がタスクID
        return selected.split()[0]

    # フォールバック: 番号入力で選択
    typer.echo("Select a task:")
    for i, line in enumerate(lines, 1):
        typer.echo(f"  {i}) {line}")
    choice = input("Enter number: ").strip()
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(tasks):
            return tasks[idx]["id"]
    except ValueError:
        pass
    typer.echo("Invalid selection.")
    raise typer.Exit(1)


def dispatch(
    task_id: str = typer.Argument(None, help="タスクID（省略時はfzfで選択）"),
) -> None:
    """タスクをディスパッチし、tmux上でClaude Codeセッションを起動する。"""
    if task_id is None:
        # ディスパッチ可能なステータス（todo, in_progress）のタスクを取得
        tasks = api_client.get_tasks(status="todo") + api_client.get_tasks(
            status="in_progress"
        )
        if not tasks:
            typer.echo("No dispatchable tasks (status: todo or in_progress)")
            raise typer.Exit()
        task_id = _select_with_fzf(tasks)

    result = api_client.dispatch_task(task_id)
    typer.echo(f"Dispatched: {result['tmux_name']} (session: {result['id']})")
    typer.echo(f"Attach with: task attach {result['tmux_name']}")
