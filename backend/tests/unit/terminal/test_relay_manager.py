"""Unit tests for TerminalRelayManager."""

from unittest.mock import AsyncMock, patch

from app.terminal.relay import TerminalRelayManager


@patch("app.terminal.relay.TerminalRelay")
async def test_get_or_create_creates_new(MockRelay):
    """get_or_create creates and starts a new relay."""
    mock_relay = AsyncMock()
    mock_relay.tmux_name = "session-1"
    MockRelay.return_value = mock_relay

    manager = TerminalRelayManager()
    relay = await manager.get_or_create("session-1")

    assert relay is mock_relay
    assert "session-1" in manager._relays
    mock_relay.start.assert_called_once()


@patch("app.terminal.relay.TerminalRelay")
async def test_get_or_create_returns_existing(MockRelay):
    """get_or_create returns the same relay for the same tmux_name."""
    mock_relay = AsyncMock()
    mock_relay.tmux_name = "session-1"
    MockRelay.return_value = mock_relay

    manager = TerminalRelayManager()
    relay1 = await manager.get_or_create("session-1")
    relay2 = await manager.get_or_create("session-1")

    assert relay1 is relay2
    # start should only be called once
    mock_relay.start.assert_called_once()


@patch("app.terminal.relay.TerminalRelay")
async def test_remove_stops_relay(MockRelay):
    """remove stops the relay and removes it from the mapping."""
    mock_relay = AsyncMock()
    mock_relay.tmux_name = "session-1"
    MockRelay.return_value = mock_relay

    manager = TerminalRelayManager()
    await manager.get_or_create("session-1")
    await manager.remove("session-1")

    assert "session-1" not in manager._relays
    mock_relay.stop.assert_called_once()


async def test_remove_nonexistent_is_safe():
    """remove with unknown tmux_name does not raise."""
    manager = TerminalRelayManager()
    await manager.remove("nonexistent")


@patch("app.terminal.relay.TerminalRelay")
async def test_recreate_after_remove(MockRelay):
    """After remove, get_or_create creates a fresh relay."""
    mock_relay1 = AsyncMock()
    mock_relay1.tmux_name = "session-1"
    mock_relay2 = AsyncMock()
    mock_relay2.tmux_name = "session-1"
    MockRelay.side_effect = [mock_relay1, mock_relay2]

    manager = TerminalRelayManager()
    relay1 = await manager.get_or_create("session-1")
    await manager.remove("session-1")
    relay2 = await manager.get_or_create("session-1")

    assert relay1 is not relay2
    assert "session-1" in manager._relays


@patch("app.terminal.relay.TerminalRelay")
async def test_cleanup_all(MockRelay):
    """cleanup_all stops all relays and clears the mapping."""
    mock_relay1 = AsyncMock()
    mock_relay1.tmux_name = "session-1"
    mock_relay2 = AsyncMock()
    mock_relay2.tmux_name = "session-2"
    MockRelay.side_effect = [mock_relay1, mock_relay2]

    manager = TerminalRelayManager()
    await manager.get_or_create("session-1")
    await manager.get_or_create("session-2")

    await manager.cleanup_all()

    assert len(manager._relays) == 0
    mock_relay1.stop.assert_called_once()
    mock_relay2.stop.assert_called_once()
