"""TerminalRelay: bridges tmux sessions and WebSocket clients."""

import asyncio
import logging
import os
import tempfile
from pathlib import Path

from fastapi import WebSocket

from app.sessions import tmux_gateway

logger = logging.getLogger(__name__)


class TerminalRelay:
    """Relay between a tmux session and WebSocket clients.

    When multiple clients connect to the same tmux session,
    output is broadcast to all of them.
    """

    def __init__(self, tmux_name: str) -> None:
        self.tmux_name = tmux_name
        self._clients: set[WebSocket] = set()
        self._pipe_read_task: asyncio.Task[None] | None = None
        self._pipe_path: Path | None = None

    async def start(self) -> None:
        """Start pipe-pane and launch the output reader task."""
        # 1. Create a FIFO (named pipe) in a temp directory
        pipe_dir = Path(tempfile.mkdtemp())
        self._pipe_path = pipe_dir / f"tmux-{self.tmux_name}.pipe"
        os.mkfifo(self._pipe_path)

        # 2. Start the reader task BEFORE pipe-pane to avoid race condition
        self._pipe_read_task = asyncio.create_task(self._read_pipe())

        # 3. Start tmux pipe-pane to redirect output to the FIFO
        await tmux_gateway.pipe_pane(self.tmux_name, f"cat > {self._pipe_path}")

    async def stop(self) -> None:
        """Stop pipe-pane and clean up resources."""
        # Stop pipe-pane
        try:
            await tmux_gateway.pipe_pane_stop(self.tmux_name)
        except Exception:
            logger.warning("Failed to stop pipe-pane for %s", self.tmux_name)

        # Cancel the reader task
        if self._pipe_read_task and not self._pipe_read_task.done():
            self._pipe_read_task.cancel()
            try:
                await self._pipe_read_task
            except asyncio.CancelledError:
                pass

        # Remove FIFO and its directory
        if self._pipe_path:
            pipe_dir = self._pipe_path.parent
            self._pipe_path.unlink(missing_ok=True)
            try:
                pipe_dir.rmdir()
            except OSError:
                pass

    def add_client(self, ws: WebSocket) -> None:
        """Add a WebSocket client."""
        self._clients.add(ws)

    def remove_client(self, ws: WebSocket) -> None:
        """Remove a WebSocket client."""
        self._clients.discard(ws)

    async def send_input(self, data: str) -> None:
        """Send input to tmux via send-keys -l.

        Splits on \\r to handle Enter separately, since -l (literal mode)
        cannot send control characters.
        """
        parts = data.split("\r")
        for i, part in enumerate(parts):
            if part:
                await tmux_gateway.send_keys_literal(self.tmux_name, part)
            # Send Enter between parts (not after the last element)
            if i < len(parts) - 1:
                await tmux_gateway.send_keys_enter(self.tmux_name)

    async def resize(self, cols: int, rows: int) -> None:
        """Resize the tmux window. Last-writer-wins for multiple clients."""
        await tmux_gateway.resize_window(self.tmux_name, cols, rows)

    async def capture_scrollback(self) -> bytes:
        """Capture scrollback buffer from tmux."""
        return await tmux_gateway.capture_pane(self.tmux_name)

    async def _read_pipe(self) -> None:
        """Read from the FIFO and broadcast to all connected clients.

        Retries on EOF to handle the case where the pipe-pane writer (cat)
        hasn't connected yet or temporarily disconnects (e.g. during React
        strict mode double-mount).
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
    """Manages TerminalRelay instances by tmux_name."""

    REMOVE_GRACE_PERIOD = 2.0  # seconds to wait before actually removing a relay

    def __init__(self) -> None:
        self._relays: dict[str, TerminalRelay] = {}
        self._pending_removals: dict[str, asyncio.Task[None]] = {}
        self._creating: dict[str, asyncio.Event] = {}

    async def get_or_create(self, tmux_name: str) -> TerminalRelay:
        """Return existing relay or create and start a new one."""
        # Cancel pending removal if a new client connects
        pending = self._pending_removals.pop(tmux_name, None)
        if pending and not pending.done():
            pending.cancel()

        if tmux_name in self._relays:
            return self._relays[tmux_name]

        # Another coroutine is already creating this relay — wait for it
        if tmux_name in self._creating:
            await self._creating[tmux_name].wait()
            return self._relays[tmux_name]

        # Mark as creating to prevent concurrent creation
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
        """Schedule relay removal after a grace period.

        This handles React strict mode double-mount: the first mount connects
        then immediately disconnects, and the second mount reconnects.
        The grace period keeps pipe-pane alive across the reconnect.
        """
        self._pending_removals[tmux_name] = asyncio.create_task(
            self._deferred_remove(tmux_name)
        )

    async def _deferred_remove(self, tmux_name: str) -> None:
        """Actually remove a relay after the grace period."""
        await asyncio.sleep(self.REMOVE_GRACE_PERIOD)
        self._pending_removals.pop(tmux_name, None)
        relay = self._relays.pop(tmux_name, None)
        if relay:
            await relay.stop()

    async def cleanup_all(self) -> None:
        """Stop all relays (called on app shutdown)."""
        for task in self._pending_removals.values():
            task.cancel()
        self._pending_removals.clear()
        for relay in self._relays.values():
            await relay.stop()
        self._relays.clear()
