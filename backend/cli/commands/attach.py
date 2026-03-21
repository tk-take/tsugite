"""tmuxセッションへのアタッチコマンド。

指定されたtmuxセッションにCLIプロセスを引き渡してアタッチする。
"""

import os

import typer


def attach(
    target: str = typer.Argument(..., help="セッションIDまたはtmuxセッション名"),
) -> None:
    """tmuxセッションにアタッチする。"""
    # execvpでプロセスを置き換え、tmuxに制御を引き渡す
    os.execvp("tmux", ["tmux", "attach-session", "-t", target])
