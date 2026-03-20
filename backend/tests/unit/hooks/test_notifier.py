"""Tests for app.hooks.notifier."""

import asyncio
import logging
from unittest.mock import AsyncMock, patch

import pytest

from app.hooks.notifier import _ICON_PATH, send_macos_notification

PATCH_TARGET = "app.hooks.notifier.asyncio.create_subprocess_exec"
ICON_PATH_EXISTS = "app.hooks.notifier._ICON_PATH"


class TestSendMacosNotification:
    @pytest.mark.asyncio
    async def test_success_suspended(self) -> None:
        mock_proc = AsyncMock()
        mock_proc.returncode = 0
        mock_proc.communicate = AsyncMock(return_value=(b"", b""))

        with patch(PATCH_TARGET, return_value=mock_proc) as mock_exec:
            await send_macos_notification("Fix bug", "task-001-1")

            args = mock_exec.call_args
            assert args[0][:7] == (
                "terminal-notifier",
                "-title",
                "tsugite: ユーザー入力待ち",
                "-message",
                "Fix bug — task-001-1",
                "-sound",
                "default",
            )
            # -appIcon is optional (depends on file existence)
            if _ICON_PATH.exists():
                assert args[0][7:9] == ("-appIcon", str(_ICON_PATH))
            assert args[1] == {
                "stdout": asyncio.subprocess.DEVNULL,
                "stderr": asyncio.subprocess.PIPE,
            }

    @pytest.mark.asyncio
    async def test_success_stopped(self) -> None:
        mock_proc = AsyncMock()
        mock_proc.returncode = 0
        mock_proc.communicate = AsyncMock(return_value=(b"", b""))

        with patch(PATCH_TARGET, return_value=mock_proc) as mock_exec:
            await send_macos_notification("Fix bug", "task-001-1", status="stopped")

            args = mock_exec.call_args
            assert args[0][:7] == (
                "terminal-notifier",
                "-title",
                "tsugite: ユーザー確認待ち",
                "-message",
                "Fix bug — task-001-1",
                "-sound",
                "default",
            )
            if _ICON_PATH.exists():
                assert args[0][7:9] == ("-appIcon", str(_ICON_PATH))
            assert args[1] == {
                "stdout": asyncio.subprocess.DEVNULL,
                "stderr": asyncio.subprocess.PIPE,
            }

    @pytest.mark.asyncio
    async def test_failure_logs_warning(self, caplog: pytest.LogCaptureFixture) -> None:
        mock_proc = AsyncMock()
        mock_proc.returncode = 1
        mock_proc.communicate = AsyncMock(return_value=(b"", b"some error"))

        with patch(PATCH_TARGET, return_value=mock_proc):
            with caplog.at_level(logging.WARNING, logger="app.hooks.notifier"):
                await send_macos_notification("Fix bug", "task-001-1")

            assert any("macOS notification failed" in r.message for r in caplog.records)
            assert any("some error" in r.message for r in caplog.records)

    @pytest.mark.asyncio
    async def test_exception_logs_warning(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        with patch(
            PATCH_TARGET,
            side_effect=OSError("not found"),
        ):
            with caplog.at_level(logging.WARNING, logger="app.hooks.notifier"):
                await send_macos_notification("Fix bug", "task-001-1")

            assert any("macOS notification failed" in r.message for r in caplog.records)
