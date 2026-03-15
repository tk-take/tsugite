"""Unit tests for TerminalRelay."""

from unittest.mock import AsyncMock, MagicMock, patch

from app.terminal.relay import TerminalRelay


class TestClientManagement:
    """Tests for add_client / remove_client."""

    def test_add_client(self):
        relay = TerminalRelay("test-session")
        ws = MagicMock()
        relay.add_client(ws)
        assert ws in relay._clients

    def test_add_multiple_clients(self):
        relay = TerminalRelay("test-session")
        ws1 = MagicMock()
        ws2 = MagicMock()
        relay.add_client(ws1)
        relay.add_client(ws2)
        assert len(relay._clients) == 2

    def test_remove_client(self):
        relay = TerminalRelay("test-session")
        ws = MagicMock()
        relay.add_client(ws)
        relay.remove_client(ws)
        assert ws not in relay._clients

    def test_remove_nonexistent_client_is_safe(self):
        relay = TerminalRelay("test-session")
        ws = MagicMock()
        # Should not raise
        relay.remove_client(ws)
        assert len(relay._clients) == 0


class TestSendInput:
    """Tests for send_input escape handling."""

    @patch("app.terminal.relay.tmux_gateway")
    async def test_simple_text(self, mock_gw):
        mock_gw.send_keys_literal = AsyncMock()
        mock_gw.send_keys_enter = AsyncMock()

        relay = TerminalRelay("test-session")
        await relay.send_input("hello")

        mock_gw.send_keys_literal.assert_called_once_with("test-session", "hello")
        mock_gw.send_keys_enter.assert_not_called()

    @patch("app.terminal.relay.tmux_gateway")
    async def test_text_with_enter(self, mock_gw):
        mock_gw.send_keys_literal = AsyncMock()
        mock_gw.send_keys_enter = AsyncMock()

        relay = TerminalRelay("test-session")
        await relay.send_input("ls -la\r")

        mock_gw.send_keys_literal.assert_called_once_with("test-session", "ls -la")
        mock_gw.send_keys_enter.assert_called_once_with("test-session")

    @patch("app.terminal.relay.tmux_gateway")
    async def test_multiple_lines(self, mock_gw):
        mock_gw.send_keys_literal = AsyncMock()
        mock_gw.send_keys_enter = AsyncMock()

        relay = TerminalRelay("test-session")
        await relay.send_input("hello\rworld\r")

        assert mock_gw.send_keys_literal.call_count == 2
        assert mock_gw.send_keys_enter.call_count == 2

    @patch("app.terminal.relay.tmux_gateway")
    async def test_only_enter(self, mock_gw):
        mock_gw.send_keys_literal = AsyncMock()
        mock_gw.send_keys_enter = AsyncMock()

        relay = TerminalRelay("test-session")
        await relay.send_input("\r")

        mock_gw.send_keys_literal.assert_not_called()
        mock_gw.send_keys_enter.assert_called_once_with("test-session")

    @patch("app.terminal.relay.tmux_gateway")
    async def test_empty_string(self, mock_gw):
        mock_gw.send_keys_literal = AsyncMock()
        mock_gw.send_keys_enter = AsyncMock()

        relay = TerminalRelay("test-session")
        await relay.send_input("")

        mock_gw.send_keys_literal.assert_not_called()
        mock_gw.send_keys_enter.assert_not_called()


class TestResize:
    """Tests for resize parameter passing."""

    @patch("app.terminal.relay.tmux_gateway")
    async def test_resize_calls_gateway(self, mock_gw):
        mock_gw.resize_window = AsyncMock()

        relay = TerminalRelay("test-session")
        await relay.resize(120, 40)

        mock_gw.resize_window.assert_called_once_with("test-session", 120, 40)


class TestCaptureScrollback:
    """Tests for capture_scrollback."""

    @patch("app.terminal.relay.tmux_gateway")
    async def test_capture_returns_bytes(self, mock_gw):
        mock_gw.capture_pane = AsyncMock(return_value=b"scrollback content")

        relay = TerminalRelay("test-session")
        result = await relay.capture_scrollback()

        assert result == b"scrollback content"
        mock_gw.capture_pane.assert_called_once_with("test-session")
