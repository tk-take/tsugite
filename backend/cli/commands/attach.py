"""task attach command."""

import os

import typer


def attach(
    target: str = typer.Argument(..., help="セッションIDまたはtmuxセッション名"),
) -> None:
    os.execvp("tmux", ["tmux", "attach-session", "-t", target])
