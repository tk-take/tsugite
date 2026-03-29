"""Unit tests for tmux_gateway module.

All tests mock asyncio.create_subprocess_exec to verify command assembly
without requiring actual tmux installation.
"""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.exceptions import TmuxCommandFailed
from app.sessions import tmux_gateway


def _make_mock_process(returncode: int = 0, stdout: bytes = b"", stderr: bytes = b""):
    """Create a mock process with the given return code and outputs."""
    proc = MagicMock(spec=asyncio.subprocess.Process)
    proc.returncode = returncode

    # stdout and stderr are StreamReader-like objects with async read
    mock_stdout = MagicMock()
    mock_stdout.read = AsyncMock(return_value=stdout)
    proc.stdout = mock_stdout

    mock_stderr = MagicMock()
    mock_stderr.read = AsyncMock(return_value=stderr)
    proc.stderr = mock_stderr

    proc.wait = AsyncMock()
    return proc


@pytest.fixture
def mock_subprocess():
    """Fixture that patches asyncio.create_subprocess_exec."""
    with patch("app.sessions.tmux_gateway.asyncio.create_subprocess_exec") as mock:
        yield mock


class TestIsAvailable:
    @pytest.mark.asyncio
    async def test_available_when_tmux_installed(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        result = await tmux_gateway.is_available()

        assert result is True
        mock_subprocess.assert_called_once_with(
            "tmux",
            "-V",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_unavailable_when_tmux_not_installed(self, mock_subprocess):
        mock_subprocess.side_effect = FileNotFoundError()

        result = await tmux_gateway.is_available()

        assert result is False

    @pytest.mark.asyncio
    async def test_unavailable_when_tmux_fails(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=1)

        result = await tmux_gateway.is_available()

        assert result is False


class TestNewSession:
    @pytest.mark.asyncio
    async def test_creates_session_without_env(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.new_session("task-001-1")

        mock_subprocess.assert_called_once_with(
            "tmux",
            "new-session",
            "-d",
            "-s",
            "task-001-1",
            "claude --model sonnet --permission-mode auto; tmux kill-session -t task-001-1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_creates_session_with_env(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.new_session(
            "task-001-1",
            env={"TASK_ID": "task-001", "SESSION_ID": "abc-123"},
        )

        mock_subprocess.assert_called_once_with(
            "tmux",
            "new-session",
            "-d",
            "-s",
            "task-001-1",
            "-e",
            "TASK_ID=task-001",
            "-e",
            "SESSION_ID=abc-123",
            "claude --model sonnet --permission-mode auto; tmux kill-session -t task-001-1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_creates_session_with_working_dir(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.new_session(
            "task-001-1",
            working_dir=Path("/tmp/taskbase"),
        )

        mock_subprocess.assert_called_once_with(
            "tmux",
            "new-session",
            "-d",
            "-s",
            "task-001-1",
            "-c",
            "/tmp/taskbase",
            "claude --model sonnet --permission-mode auto; tmux kill-session -t task-001-1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_creates_session_with_env_and_working_dir(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.new_session(
            "task-001-1",
            env={"TASK_ID": "task-001"},
            working_dir=Path("/tmp/taskbase"),
        )

        mock_subprocess.assert_called_once_with(
            "tmux",
            "new-session",
            "-d",
            "-s",
            "task-001-1",
            "-c",
            "/tmp/taskbase",
            "-e",
            "TASK_ID=task-001",
            "claude --model sonnet --permission-mode auto; tmux kill-session -t task-001-1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_raises_on_failure(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(
            returncode=1, stderr=b"duplicate session"
        )

        with pytest.raises(TmuxCommandFailed):
            await tmux_gateway.new_session("task-001-1")


class TestNewSessionWithResume:
    @pytest.mark.asyncio
    async def test_creates_session_with_resume(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.new_session_with_resume(
            "task-001-2",
            claude_session_id="claude-uuid-123",
        )

        mock_subprocess.assert_called_once_with(
            "tmux",
            "new-session",
            "-d",
            "-s",
            "task-001-2",
            "claude --resume claude-uuid-123 --model sonnet --permission-mode auto; "
            "tmux kill-session -t task-001-2",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_creates_session_with_resume_env_and_working_dir(
        self, mock_subprocess
    ):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.new_session_with_resume(
            "task-001-2",
            claude_session_id="claude-uuid-123",
            env={"TASK_ID": "task-001", "SESSION_ID": "sess-002"},
            working_dir=Path("/tmp/taskbase"),
        )

        mock_subprocess.assert_called_once_with(
            "tmux",
            "new-session",
            "-d",
            "-s",
            "task-001-2",
            "-c",
            "/tmp/taskbase",
            "-e",
            "TASK_ID=task-001",
            "-e",
            "SESSION_ID=sess-002",
            "claude --resume claude-uuid-123 --model sonnet --permission-mode auto; "
            "tmux kill-session -t task-001-2",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_quotes_special_chars_in_session_id(self, mock_subprocess):
        """Session ID with special chars should be properly quoted."""
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.new_session_with_resume(
            "task-001-2",
            claude_session_id="id; rm -rf /",
        )

        call_args = mock_subprocess.call_args
        shell_cmd = call_args[0][-1]
        # shlex.quote should prevent injection
        assert "rm -rf" not in shell_cmd or "'" in shell_cmd

    @pytest.mark.asyncio
    async def test_raises_on_failure(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(
            returncode=1, stderr=b"duplicate session"
        )

        with pytest.raises(TmuxCommandFailed):
            await tmux_gateway.new_session_with_resume(
                "task-001-2", claude_session_id="claude-uuid-123"
            )


class TestSendKeys:
    @pytest.mark.asyncio
    async def test_sends_keys(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.send_keys("task-001-1", "claude")

        mock_subprocess.assert_called_once_with(
            "tmux",
            "send-keys",
            "-t",
            "task-001-1",
            "claude",
            "Enter",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_raises_on_failure(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(
            returncode=1, stderr=b"session not found"
        )

        with pytest.raises(TmuxCommandFailed):
            await tmux_gateway.send_keys("task-001-1", "claude")


class TestSendTextViaBuffer:
    @pytest.mark.asyncio
    async def test_sends_text_via_buffer(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        with patch("app.sessions.tmux_gateway.tempfile.NamedTemporaryFile") as mock_tmp:
            mock_file = MagicMock()
            mock_file.name = "/tmp/test_buffer.txt"
            mock_file.__enter__ = MagicMock(return_value=mock_file)
            mock_file.__exit__ = MagicMock(return_value=False)
            mock_tmp.return_value = mock_file

            with patch("app.sessions.tmux_gateway.Path") as mock_path:
                mock_path_instance = MagicMock()
                mock_path.return_value = mock_path_instance

                await tmux_gateway.send_text_via_buffer(
                    "task-001-1", "# Task\nDo stuff"
                )

        # Verify the text was written to temp file
        mock_file.write.assert_called_once_with("# Task\nDo stuff")

        # Verify tmux commands were called in order
        calls = mock_subprocess.call_args_list
        assert len(calls) == 3

        # 1. load-buffer
        assert calls[0].args == (
            "tmux",
            "load-buffer",
            "/tmp/test_buffer.txt",
        )

        # 2. paste-buffer
        assert calls[1].args == (
            "tmux",
            "paste-buffer",
            "-t",
            "task-001-1",
        )

        # 3. send-keys Enter (via send_keys_enter)
        assert calls[2].args == (
            "tmux",
            "send-keys",
            "-t",
            "task-001-1",
            "Enter",
        )

        # Verify temp file cleanup
        mock_path.assert_called_with("/tmp/test_buffer.txt")
        mock_path_instance.unlink.assert_called_once_with(missing_ok=True)

    @pytest.mark.asyncio
    async def test_cleans_up_on_load_buffer_failure(self, mock_subprocess):
        """Temp file is cleaned up even if load-buffer fails."""
        mock_subprocess.return_value = _make_mock_process(
            returncode=1, stderr=b"load-buffer failed"
        )

        with patch("app.sessions.tmux_gateway.tempfile.NamedTemporaryFile") as mock_tmp:
            mock_file = MagicMock()
            mock_file.name = "/tmp/test_buffer.txt"
            mock_file.__enter__ = MagicMock(return_value=mock_file)
            mock_file.__exit__ = MagicMock(return_value=False)
            mock_tmp.return_value = mock_file

            with patch("app.sessions.tmux_gateway.Path") as mock_path:
                mock_path_instance = MagicMock()
                mock_path.return_value = mock_path_instance

                with pytest.raises(TmuxCommandFailed):
                    await tmux_gateway.send_text_via_buffer("task-001-1", "text")

        # Verify temp file is still cleaned up
        mock_path_instance.unlink.assert_called_once_with(missing_ok=True)


class TestHasSession:
    @pytest.mark.asyncio
    async def test_returns_true_when_session_exists(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        result = await tmux_gateway.has_session("task-001-1")

        assert result is True
        mock_subprocess.assert_called_once_with(
            "tmux",
            "has-session",
            "-t",
            "task-001-1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_returns_false_when_session_missing(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=1)

        result = await tmux_gateway.has_session("task-001-1")

        assert result is False

    @pytest.mark.asyncio
    async def test_does_not_raise_on_failure(self, mock_subprocess):
        """has_session should return bool, never raise TmuxCommandFailed."""
        mock_subprocess.return_value = _make_mock_process(
            returncode=1, stderr=b"no server running"
        )

        result = await tmux_gateway.has_session("nonexistent")

        assert result is False


class TestKillSession:
    @pytest.mark.asyncio
    async def test_kills_session(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0)

        await tmux_gateway.kill_session("task-001-1")

        mock_subprocess.assert_called_once_with(
            "tmux",
            "kill-session",
            "-t",
            "task-001-1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_raises_on_failure(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(
            returncode=1, stderr=b"session not found"
        )

        with pytest.raises(TmuxCommandFailed):
            await tmux_gateway.kill_session("task-001-1")


class TestListSessions:
    @pytest.mark.asyncio
    async def test_returns_session_names(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(
            returncode=0, stdout=b"task-001-1\ntask-002-1\ntask-003-2\n"
        )

        result = await tmux_gateway.list_sessions()

        assert result == ["task-001-1", "task-002-1", "task-003-2"]
        mock_subprocess.assert_called_once_with(
            "tmux",
            "list-sessions",
            "-F",
            "#{session_name}",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_sessions(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(returncode=0, stdout=b"")

        result = await tmux_gateway.list_sessions()

        assert result == []

    @pytest.mark.asyncio
    async def test_raises_on_failure(self, mock_subprocess):
        mock_subprocess.return_value = _make_mock_process(
            returncode=1, stderr=b"no server running"
        )

        with pytest.raises(TmuxCommandFailed):
            await tmux_gateway.list_sessions()


class TestWaitForReady:
    @pytest.mark.asyncio
    async def test_ready_immediately(self, mock_subprocess):
        """Returns immediately when prompt is detected on first poll."""
        mock_subprocess.return_value = _make_mock_process(
            returncode=0, stdout=b"Welcome to Claude Code\n\n> "
        )

        await tmux_gateway.wait_for_ready("task-001-1", timeout=5.0, interval=0.1)

    @pytest.mark.asyncio
    async def test_ready_after_several_polls(self, mock_subprocess):
        """Returns after prompt appears on a subsequent poll."""
        not_ready = _make_mock_process(returncode=0, stdout=b"Loading...\n")
        ready = _make_mock_process(returncode=0, stdout=b"Loading...\nReady\n> ")
        mock_subprocess.side_effect = [not_ready, not_ready, ready]

        with patch("app.sessions.tmux_gateway.asyncio.sleep", new_callable=AsyncMock):
            await tmux_gateway.wait_for_ready("task-001-1", timeout=5.0, interval=0.1)

        # capture_pane called 3 times (2 not ready + 1 ready)
        assert mock_subprocess.call_count == 3

    @pytest.mark.asyncio
    async def test_timeout_raises(self, mock_subprocess):
        """Raises TmuxCommandFailed when prompt never appears."""
        mock_subprocess.return_value = _make_mock_process(
            returncode=0, stdout=b"Still loading...\n"
        )

        with patch("app.sessions.tmux_gateway.asyncio.sleep", new_callable=AsyncMock):
            with pytest.raises(TmuxCommandFailed, match="did not become ready"):
                await tmux_gateway.wait_for_ready(
                    "task-001-1", timeout=0.3, interval=0.1
                )

    @pytest.mark.asyncio
    async def test_prompt_with_ansi_escapes(self, mock_subprocess):
        """Detects prompt even with ANSI escape sequences."""
        mock_subprocess.return_value = _make_mock_process(
            returncode=0,
            stdout=b"\x1b[32mClaude\x1b[0m\n\x1b[1m>\x1b[0m ",
        )

        await tmux_gateway.wait_for_ready("task-001-1", timeout=5.0, interval=0.1)

    @pytest.mark.asyncio
    async def test_ready_with_unicode_prompt(self, mock_subprocess):
        """Detects the Unicode ❯ (U+276F) prompt used by Claude Code."""
        mock_subprocess.return_value = _make_mock_process(
            returncode=0,
            stdout="Welcome to Claude Code\n\n❯ ".encode(),
        )

        await tmux_gateway.wait_for_ready("task-001-1", timeout=5.0, interval=0.1)

    @pytest.mark.asyncio
    async def test_unicode_prompt_with_ansi_escapes(self, mock_subprocess):
        """Detects Unicode ❯ prompt even with ANSI escape sequences."""
        mock_subprocess.return_value = _make_mock_process(
            returncode=0,
            stdout=b"\x1b[32mClaude\x1b[0m\n\x1b[1m\xe2\x9d\xaf\x1b[0m ",
        )

        await tmux_gateway.wait_for_ready("task-001-1", timeout=5.0, interval=0.1)

    @pytest.mark.asyncio
    async def test_ready_with_nbsp_after_prompt(self, mock_subprocess):
        """Detects ❯ prompt followed by NBSP (U+00A0) and space."""
        # Real Claude Code output: ❯ + NBSP + SPACE
        mock_subprocess.return_value = _make_mock_process(
            returncode=0,
            stdout=b"Welcome to Claude Code\n\n\xe2\x9d\xaf \xc2\xa0 \x20",
        )

        await tmux_gateway.wait_for_ready("task-001-1", timeout=5.0, interval=0.1)

    @pytest.mark.asyncio
    async def test_ready_with_nbsp_after_ascii_prompt(self, mock_subprocess):
        """Detects > prompt followed by NBSP (U+00A0)."""
        mock_subprocess.return_value = _make_mock_process(
            returncode=0,
            stdout=b"Ready\n> \xc2\xa0",
        )

        await tmux_gateway.wait_for_ready("task-001-1", timeout=5.0, interval=0.1)
