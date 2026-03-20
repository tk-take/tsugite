import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """Base event class."""

    type: str

    def to_dict(self) -> dict[str, Any]:
        raise NotImplementedError


@dataclass
class SessionStatusChanged(Event):
    """Fired when a session's status changes via hooks."""

    type: str = field(default="session_status_changed", init=False)
    session_id: str = ""
    task_id: str = ""
    new_status: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "data": {
                "session_id": self.session_id,
                "task_id": self.task_id,
                "new_status": self.new_status,
            },
        }


@dataclass
class TaskCreated(Event):
    """Fired when a task is created via a task creation session."""

    type: str = field(default="task_created", init=False)
    task_id: str = ""
    session_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "data": {
                "task_id": self.task_id,
                "session_id": self.session_id,
            },
        }


class EventBus:
    """In-process async event bus using asyncio.Queue."""

    def __init__(self) -> None:
        self._subscribers: list[asyncio.Queue[Event]] = []

    def subscribe(self) -> asyncio.Queue[Event]:
        """Add a subscriber and return its queue."""
        queue: asyncio.Queue[Event] = asyncio.Queue()
        self._subscribers.append(queue)
        logger.debug("EventBus: subscriber added (total: %d)", len(self._subscribers))
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Event]) -> None:
        """Remove a subscriber."""
        try:
            self._subscribers.remove(queue)
            logger.debug(
                "EventBus: subscriber removed (total: %d)", len(self._subscribers)
            )
        except ValueError:
            pass

    async def publish(self, event: Event) -> None:
        """Publish an event to all subscribers."""
        logger.info(
            "EventBus: publishing %s (subscribers: %d)",
            event.type,
            len(self._subscribers),
        )
        for queue in self._subscribers:
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning("EventBus: subscriber queue full, dropping event")


# Module-level singleton
event_bus = EventBus()
