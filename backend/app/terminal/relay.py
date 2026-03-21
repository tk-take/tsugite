"""TerminalRelay: tmuxセッションとWebSocketクライアント間の入出力中継。

tmux pipe-pane でターミナル出力をFIFO経由で読み取り、接続中の全WebSocketクライアントに
バイナリフレームで配信する。入力はsend-keys経由でtmuxに中継する。
"""

import asyncio
import logging
import os
import tempfile
from pathlib import Path

from fastapi import WebSocket

from app.sessions import tmux_gateway

logger = logging.getLogger(__name__)


class TerminalRelay:
    """tmuxセッションとWebSocketクライアント群の間を中継する。

    同一tmuxセッションに複数クライアントが接続した場合、出力は全クライアントに配信される。
    """

    def __init__(self, tmux_name: str) -> None:
        self.tmux_name = tmux_name
        self._clients: set[WebSocket] = set()
        self._pipe_read_task: asyncio.Task[None] | None = None
        self._pipe_path: Path | None = None

    async def start(self) -> None:
        """pipe-paneを開始し、FIFO読み取りタスクを起動する。"""
        # 1. 一時ディレクトリにFIFO（名前付きパイプ）を作成
        pipe_dir = Path(tempfile.mkdtemp())
        self._pipe_path = pipe_dir / f"tmux-{self.tmux_name}.pipe"
        os.mkfifo(self._pipe_path)

        # 2. pipe-paneより先にreaderを起動し、writer不在によるSIGPIPEを回避
        self._pipe_read_task = asyncio.create_task(self._read_pipe())

        # 3. tmux pipe-paneで出力をFIFOにリダイレクト
        await tmux_gateway.pipe_pane(self.tmux_name, f"cat > {self._pipe_path}")

    async def stop(self) -> None:
        """pipe-paneを停止し、FIFOなどのリソースをクリーンアップする。"""
        try:
            await tmux_gateway.pipe_pane_stop(self.tmux_name)
        except Exception:
            logger.warning("Failed to stop pipe-pane for %s", self.tmux_name)

        if self._pipe_read_task and not self._pipe_read_task.done():
            self._pipe_read_task.cancel()
            try:
                await self._pipe_read_task
            except asyncio.CancelledError:
                pass

        if self._pipe_path:
            pipe_dir = self._pipe_path.parent
            self._pipe_path.unlink(missing_ok=True)
            try:
                pipe_dir.rmdir()
            except OSError:
                pass

    def add_client(self, ws: WebSocket) -> None:
        """WebSocketクライアントを追加する。"""
        self._clients.add(ws)

    def remove_client(self, ws: WebSocket) -> None:
        """WebSocketクライアントを削除する。"""
        self._clients.discard(ws)

    async def send_input(self, data: str) -> None:
        """tmuxにキー入力を中継する。

        \\rを区切りとして分割し、リテラル部分は-lで、\\rはEnterキーとして個別送信する。
        -l（リテラルモード）では制御文字を送信できないため。
        """
        parts = data.split("\r")
        for i, part in enumerate(parts):
            if part:
                await tmux_gateway.send_keys_literal(self.tmux_name, part)
            if i < len(parts) - 1:
                await tmux_gateway.send_keys_enter(self.tmux_name)

    async def resize(self, cols: int, rows: int) -> None:
        """tmuxウィンドウをリサイズする。複数クライアント時はlast-writer-wins。"""
        await tmux_gateway.resize_window(self.tmux_name, cols, rows)

    async def capture_scrollback(self) -> bytes:
        """tmux capture-paneでスクロールバックバッファを取得する。"""
        return await tmux_gateway.capture_pane(self.tmux_name)

    async def _read_pipe(self) -> None:
        """FIFOから出力を読み取り、全クライアントにブロードキャストする。

        EOF時にリトライすることで、pipe-pane writerの未接続や一時切断
        （React strict modeのdouble-mount等）に対応する。
        """
        assert self._pipe_path is not None
        loop = asyncio.get_event_loop()

        retry_count = 0
        while self._pipe_path.exists():
            print(
                f"[_read_pipe {self.tmux_name}] opening FIFO "
                f"(retry={retry_count}, clients={len(self._clients)})",
                flush=True,
            )
            fd = os.open(self._pipe_path, os.O_RDONLY | os.O_NONBLOCK)
            transport = None
            try:
                reader = asyncio.StreamReader()
                transport, _ = await loop.connect_read_pipe(
                    lambda: asyncio.StreamReaderProtocol(reader),
                    os.fdopen(fd, "rb", 0),
                )
                print(
                    f"[_read_pipe {self.tmux_name}] connected, waiting for data...",
                    flush=True,
                )
                while True:
                    data = await reader.read(4096)
                    if not data:
                        print(
                            f"[_read_pipe {self.tmux_name}] got EOF "
                            f"(clients={len(self._clients)})",
                            flush=True,
                        )
                        break  # EOF — writer disconnected, will retry
                    print(
                        f"[_read_pipe {self.tmux_name}] read {len(data)} bytes, "
                        f"broadcasting to {len(self._clients)} clients",
                        flush=True,
                    )
                    for ws in list(self._clients):
                        try:
                            await ws.send_bytes(data)
                        except Exception:
                            self._clients.discard(ws)
            finally:
                if transport is not None:
                    transport.close()

            retry_count += 1
            # Brief wait before reopening to avoid busy loop
            await asyncio.sleep(0.1)

        print(
            f"[_read_pipe {self.tmux_name}] FIFO gone, exiting reader",
            flush=True,
        )


class TerminalRelayManager:
    """tmux_name → TerminalRelay のマッピングを管理するシングルトン。"""

    # 削除前の猶予期間（秒）。React strict modeのdouble-mount対策
    REMOVE_GRACE_PERIOD = 2.0

    def __init__(self) -> None:
        self._relays: dict[str, TerminalRelay] = {}
        self._pending_removals: dict[str, asyncio.Task[None]] = {}
        self._creating: dict[str, asyncio.Event] = {}

    async def get_or_create(self, tmux_name: str) -> TerminalRelay:
        """既存のrelayを返すか、新規作成してstart()する。"""
        # 削除保留中のrelayがあればキャンセル（再接続されたため）
        pending = self._pending_removals.pop(tmux_name, None)
        if pending and not pending.done():
            pending.cancel()

        if tmux_name in self._relays:
            return self._relays[tmux_name]

        # 別のコルーチンが作成中の場合は完了を待つ
        if tmux_name in self._creating:
            await self._creating[tmux_name].wait()
            return self._relays[tmux_name]

        # 同時作成を防ぐためイベントでロック
        event = asyncio.Event()
        self._creating[tmux_name] = event
        try:
            relay = TerminalRelay(tmux_name)
            await relay.start()
            self._relays[tmux_name] = relay
        finally:
            del self._creating[tmux_name]
            event.set()

        return relay

    async def remove(self, tmux_name: str) -> None:
        """猶予期間後にrelayを削除するようスケジュールする。

        React strict modeのdouble-mount対策: 1回目のmountが接続→即切断し、
        2回目が再接続するため、猶予期間中はpipe-paneを維持する。
        """
        self._pending_removals[tmux_name] = asyncio.create_task(
            self._deferred_remove(tmux_name)
        )

    async def _deferred_remove(self, tmux_name: str) -> None:
        """猶予期間後にrelayを実際に停止・削除する。"""
        await asyncio.sleep(self.REMOVE_GRACE_PERIOD)
        self._pending_removals.pop(tmux_name, None)
        relay = self._relays.pop(tmux_name, None)
        if relay:
            await relay.stop()

    async def cleanup_all(self) -> None:
        """全relayを停止する（アプリ終了時に呼ばれる）。"""
        for task in self._pending_removals.values():
            task.cancel()
        self._pending_removals.clear()
        for relay in self._relays.values():
            await relay.stop()
        self._relays.clear()
