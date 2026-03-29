"""tmuxコマンドラッパー（asyncio.create_subprocess_exec使用）。

全てのサブプロセス呼び出しはshell=Falseで実行し、
シェルインジェクションを防止する。
"""

import asyncio
import re
import shlex
import tempfile
from pathlib import Path

from app.exceptions import TmuxCommandFailed


async def _run_tmux(*args: str, check: bool = True) -> asyncio.subprocess.Process:
    """tmuxコマンドを非同期で実行する。check=Trueの場合、失敗時にTmuxCommandFailedを発生させる。"""
    proc = await asyncio.create_subprocess_exec(
        "tmux",
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await proc.wait()
    if check and proc.returncode != 0:
        stderr = await proc.stderr.read() if proc.stderr else b""
        cmd_str = f"tmux {' '.join(args)}"
        err_msg = stderr.decode().strip()
        raise TmuxCommandFailed(f"{cmd_str} failed (exit {proc.returncode}): {err_msg}")
    return proc


async def is_available() -> bool:
    """tmuxが利用可能か `tmux -V` で確認する。未インストール時はFalse。"""
    try:
        proc = await asyncio.create_subprocess_exec(
            "tmux",
            "-V",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await proc.wait()
        return proc.returncode == 0
    except FileNotFoundError:
        return False


async def new_session(
    name: str,
    env: dict[str, str] | None = None,
    working_dir: Path | None = None,
    claude_session_id: str | None = None,
) -> None:
    """デタッチ状態でtmuxセッションを作成し、Claude Codeを起動する。

    Claude Code終了後にtmuxセッションも自動killするコマンドを設定する。
    """
    args = ["new-session", "-d", "-s", name]
    if working_dir is not None:
        args.extend(["-c", str(working_dir)])
    if env:
        for key, value in env.items():
            args.extend(["-e", f"{key}={value}"])
    claude_cmd = "claude --model sonnet --permission-mode auto"
    if claude_session_id:
        claude_cmd += f" --session-id {shlex.quote(claude_session_id)}"
    args.append(f"{claude_cmd}; tmux kill-session -t {shlex.quote(name)}")
    await _run_tmux(*args)


async def new_session_with_resume(
    name: str,
    claude_session_id: str,
    env: dict[str, str] | None = None,
    working_dir: Path | None = None,
) -> None:
    """既存のClaude Codeセッションを --resume で再開するtmuxセッションを作成する。"""
    args = ["new-session", "-d", "-s", name]
    if working_dir is not None:
        args.extend(["-c", str(working_dir)])
    if env:
        for key, value in env.items():
            args.extend(["-e", f"{key}={value}"])
    args.append(
        f"claude --resume {shlex.quote(claude_session_id)} --model sonnet --permission-mode auto; "
        f"tmux kill-session -t {shlex.quote(name)}"
    )
    await _run_tmux(*args)


async def set_environment(name: str, key: str, value: str) -> None:
    """tmuxセッションの環境変数を動的に更新する。タスク作成セッションのメタデータ変更用。"""
    await _run_tmux("set-environment", "-t", name, key, value)


async def send_keys(name: str, keys: str) -> None:
    """tmuxセッションにキーを送信する（Enter付き）。"""
    await _run_tmux("send-keys", "-t", name, keys, "Enter")


async def send_text_via_buffer(name: str, text: str) -> None:
    """一時ファイル経由でtmuxにテキストを送信する（load-buffer + paste-buffer）。

    長大テキストやエスケープが必要な文字の問題を回避するため、
    send-keysではなくバッファ経由で送信する。
    """
    tmp_path: str | None = None
    try:
        # Write text to a temporary file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as tmp:
            tmp.write(text)
            tmp_path = tmp.name

        # Load buffer from file
        await _run_tmux("load-buffer", tmp_path)

        # Paste buffer into the target session
        await _run_tmux("paste-buffer", "-t", name)

        # Send Enter to confirm
        await send_keys_enter(name)
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)


async def has_session(name: str) -> bool:
    """tmuxセッションの存在確認。例外を投げずboolを返す。"""
    proc = await _run_tmux("has-session", "-t", name, check=False)
    return proc.returncode == 0


async def kill_session(name: str) -> None:
    """tmuxセッションを強制終了する。"""
    await _run_tmux("kill-session", "-t", name)


async def send_keys_literal(name: str, text: str) -> None:
    """リテラルテキストを送信する（-lフラグでキー名解釈を無効化）。"""
    await _run_tmux("send-keys", "-t", name, "-l", text)


async def send_keys_enter(name: str) -> None:
    """Enterキーを送信する。"""
    await _run_tmux("send-keys", "-t", name, "Enter")


async def pipe_pane(name: str, command: str) -> None:
    """tmuxのpipe-paneを開始する。出力を指定コマンド（通常はFIFO）にリダイレクト。"""
    await _run_tmux("pipe-pane", "-t", name, command)


async def pipe_pane_stop(name: str) -> None:
    """tmuxのpipe-paneを停止する。"""
    await _run_tmux("pipe-pane", "-t", name, "")


async def capture_pane(name: str) -> bytes:
    """ペーン内容をスクロールバック含めてキャプチャする（最大1000行、ANSIエスケープ付き）。"""
    proc = await _run_tmux("capture-pane", "-t", name, "-p", "-e", "-S", "-1000")
    stdout = await proc.stdout.read() if proc.stdout else b""
    return stdout


async def wait_for_ready(
    name: str, timeout: float = 30.0, interval: float = 0.5
) -> None:
    """Claude Codeの入力プロンプト（>）が表示されるまでポーリングで待機する。

    capture-paneの出力からANSIエスケープを除去し、プロンプトパターンを検出する。
    タイムアウト時はTmuxCommandFailedを発生させる。
    """
    _ANSI_ESCAPE = re.compile(rb"\x1b\[[0-9;]*[a-zA-Z]")
    _READY_PATTERN = re.compile(rb"(?:>|\xe2\x9d\xaf).*$", re.MULTILINE)
    elapsed = 0.0
    while elapsed < timeout:
        output = await capture_pane(name)
        cleaned = _ANSI_ESCAPE.sub(b"", output)
        if _READY_PATTERN.search(cleaned):
            return
        await asyncio.sleep(interval)
        elapsed += interval
    raise TmuxCommandFailed(
        f"Claude Code did not become ready in {timeout}s (session: {name})"
    )


async def resize_window(name: str, cols: int, rows: int) -> None:
    """tmuxウィンドウをリサイズする。"""
    await _run_tmux("resize-window", "-t", name, "-x", str(cols), "-y", str(rows))


async def list_sessions() -> list[str]:
    """全tmuxセッション名を一覧取得する。"""
    proc = await _run_tmux("list-sessions", "-F", "#{session_name}")
    stdout = await proc.stdout.read() if proc.stdout else b""
    output = stdout.decode().strip()
    if not output:
        return []
    return output.splitlines()
