"""macOS通知の送信（terminal-notifier経由）。

Claude Codeのhooksイベント（Stop/Notification）受信時に呼び出され、
ユーザーにmacOSネイティブ通知を表示する。
失敗しても例外を上げず、WARNINGログのみ出力する。
"""

import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_ICON_PATH = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "public" / "tsugite_icon.png"

# ステータスに応じた通知タイトルのマッピング
_NOTIFICATION_TITLES: dict[str, str] = {
    "suspended": "tsugite: ユーザー入力待ち",
    "stopped": "tsugite: ユーザー確認待ち",
}


async def send_macos_notification(
    task_title: str, tmux_name: str, *, status: str = "suspended"
) -> None:
    """terminal-notifier経由でmacOS通知を送信する。

    失敗してもhook処理をブロックしないよう、例外は発生させない。
    """
    logger.debug(
        "send_macos_notification called: task_title=%r, tmux_name=%r, status=%r",
        task_title,
        tmux_name,
        status,
    )
    title = _NOTIFICATION_TITLES.get(status, _NOTIFICATION_TITLES["suspended"])
    message = f"{task_title} — {tmux_name}"
    try:
        icon_args: list[str] = []
        if _ICON_PATH.exists():
            icon_args = ["-appIcon", str(_ICON_PATH)]
        proc = await asyncio.create_subprocess_exec(
            "terminal-notifier",
            "-title",
            title,
            "-message",
            message,
            "-sound",
            "default",
            *icon_args,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            logger.warning("macOS notification failed: %s", stderr.decode())
    except Exception:
        logger.warning("macOS notification failed", exc_info=True)
