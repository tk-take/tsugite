"""task dispatch command."""

import shutil
import subprocess

import typer

from cli import api_client


def _select_with_fzf(tasks: list[dict]) -> str:
    """Use fzf to interactively select a task. Falls back to numbered prompt."""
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
        return selected.split()[0]

    # Fallback: numbered prompt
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
    if task_id is None:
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
