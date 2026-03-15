"""task new command."""

import typer

from cli import api_client


def new(
    title: str = typer.Argument(..., help="タスクのタイトル"),
    body: str = typer.Option("", help="タスクの説明"),
    priority: str = typer.Option("medium", help="優先度 (low/medium/high)"),
    tags: list[str] = typer.Option([], help="タグ"),
) -> None:
    result = api_client.post_task(title, body, priority, tags)
    typer.echo(f"Created: {result['id']} - {result['title']}")
