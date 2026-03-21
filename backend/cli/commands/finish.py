"""セッション手動終了コマンド。

実行中のセッションを手動で終了（finish）する。
セッションIDが省略された場合はfzfでインタラクティブに選択する。
"""

import shutil
import subprocess

import typer

from cli import api_client


def _select_session(sessions: list[dict]) -> str:
    """fzfでセッションをインタラクティブ選択する。fzf未インストール時は番号選択にフォールバック。"""
    lines = [f"{s['id']}  {s['tmux_name']}" for s in sessions]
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

    # フォールバック: 番号入力で選択
    typer.echo("Select a session:")
    for i, line in enumerate(lines, 1):
        typer.echo(f"  {i}) {line}")
    choice = input("Enter number: ").strip()
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(sessions):
            return sessions[idx]["id"]
    except ValueError:
        pass
    typer.echo("Invalid selection.")
    raise typer.Exit(1)


def finish(
    session_id: str = typer.Argument(
        None, help="セッションID（省略時はrunningセッションから選択）"
    ),
) -> None:
    """セッションを手動終了する。"""
    if session_id is None:
        # 実行中セッションのみ対象
        sessions = api_client.get_sessions(status="running")
        if not sessions:
            typer.echo("No running sessions")
            raise typer.Exit()
        session_id = _select_session(sessions)

    result = api_client.finish_session(session_id)
    typer.echo(f"Session finished: {result['tmux_name']} ({result['id']})")
