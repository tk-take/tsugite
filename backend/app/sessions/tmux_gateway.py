"""tmux command wrapper using asyncio.create_subprocess_exec."""

import asyncio
import re
import shlex
import tempfile
from pathlib import Path

from app.exceptions import TmuxCommandFailed


async def _run_tmux(*args: str, check: bool = True) -> asyncio.subprocess.Process:
    """Run a tmux command and return the completed process.

    Args:
        *args: Arguments to pass to tmux.
        check: If True, raise TmuxCommandFailed on non-zero exit code.

    Returns:
        The completed process.
    """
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
    """Check if tmux is available by running `tmux -V`."""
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
    """Create a new detached tmux session.

    Args:
        name: Session name.
        env: Environment variables to set via -e flags.
        working_dir: Working directory for the session.
        claude_session_id: If provided, pass --session-id to Claude Code.
    """
    args = ["new-session", "-d", "-s", name]
    if working_dir is not None:
        args.extend(["-c", str(working_dir)])
    if env:
        for key, value in env.items():
            args.extend(["-e", f"{key}={value}"])
    claude_cmd = "claude --model sonnet"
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
    """Create a new detached tmux session that resumes a Claude Code session."""
    args = ["new-session", "-d", "-s", name]
    if working_dir is not None:
        args.extend(["-c", str(working_dir)])
    if env:
        for key, value in env.items():
            args.extend(["-e", f"{key}={value}"])
    args.append(
        f"claude --resume {shlex.quote(claude_session_id)} --model sonnet; "
        f"tmux kill-session -t {shlex.quote(name)}"
    )
    await _run_tmux(*args)


async def set_environment(name: str, key: str, value: str) -> None:
    """Set an environment variable in a tmux session.

    Args:
        name: Target session name.
        key: Environment variable name.
        value: Environment variable value.
    """
    await _run_tmux("set-environment", "-t", name, key, value)


async def send_keys(name: str, keys: str) -> None:
    """Send keys to a tmux session.

    Args:
        name: Target session name.
        keys: Keys to send.
    """
    await _run_tmux("send-keys", "-t", name, keys, "Enter")


async def send_text_via_buffer(name: str, text: str) -> None:
    """Send text to a tmux session via load-buffer + paste-buffer.

    This avoids shell escaping issues with long or complex text.

    Args:
        name: Target session name.
        text: Text to send.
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
    """Check if a tmux session exists.

    Returns bool instead of raising an exception.

    Args:
        name: Session name to check.

    Returns:
        True if the session exists, False otherwise.
    """
    proc = await _run_tmux("has-session", "-t", name, check=False)
    return proc.returncode == 0


async def kill_session(name: str) -> None:
    """Kill a tmux session.

    Args:
        name: Session name to kill.
    """
    await _run_tmux("kill-session", "-t", name)


async def send_keys_literal(name: str, text: str) -> None:
    """Send literal text to a tmux session (no key name interpretation).

    Args:
        name: Target session name.
        text: Literal text to send.
    """
    await _run_tmux("send-keys", "-t", name, "-l", text)


async def send_keys_enter(name: str) -> None:
    """Send Enter key to a tmux session.

    Args:
        name: Target session name.
    """
    await _run_tmux("send-keys", "-t", name, "Enter")


async def pipe_pane(name: str, command: str) -> None:
    """Start pipe-pane for a tmux session.

    Args:
        name: Target session name.
        command: Shell command to pipe output to.
    """
    await _run_tmux("pipe-pane", "-t", name, command)


async def pipe_pane_stop(name: str) -> None:
    """Stop pipe-pane for a tmux session."""
    await _run_tmux("pipe-pane", "-t", name, "")


async def capture_pane(name: str) -> bytes:
    """Capture pane content including scrollback (max 1000 lines) with ANSI escapes.

    Args:
        name: Target session name.

    Returns:
        Raw bytes of the captured pane content.
    """
    proc = await _run_tmux("capture-pane", "-t", name, "-p", "-e", "-S", "-1000")
    stdout = await proc.stdout.read() if proc.stdout else b""
    return stdout


async def wait_for_ready(
    name: str, timeout: float = 30.0, interval: float = 0.5
) -> None:
    """Wait until Claude Code is ready for input in the tmux session.

    Polls capture_pane output for the '>' prompt that Claude Code displays
    when it is ready for input.

    Args:
        name: Target session name.
        timeout: Maximum seconds to wait before raising TmuxCommandFailed.
        interval: Seconds between polls.

    Raises:
        TmuxCommandFailed: If Claude Code does not become ready within timeout.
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
    """Resize tmux window.

    Args:
        name: Target session name.
        cols: Number of columns.
        rows: Number of rows.
    """
    await _run_tmux("resize-window", "-t", name, "-x", str(cols), "-y", str(rows))


async def list_sessions() -> list[str]:
    """List all tmux session names.

    Returns:
        List of session names.
    """
    proc = await _run_tmux("list-sessions", "-F", "#{session_name}")
    stdout = await proc.stdout.read() if proc.stdout else b""
    output = stdout.decode().strip()
    if not output:
        return []
    return output.splitlines()
