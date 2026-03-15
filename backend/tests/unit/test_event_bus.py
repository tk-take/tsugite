import asyncio

import pytest

from app.event_bus import EventBus, SessionStatusChanged


@pytest.fixture
def bus() -> EventBus:
    return EventBus()


class TestEventBusPublish:
    async def test_delivers_event_to_subscriber(self, bus: EventBus) -> None:
        queue = bus.subscribe()
        event = SessionStatusChanged(
            session_id="sess-1", task_id="task-1", new_status="finished"
        )

        await bus.publish(event)

        received = queue.get_nowait()
        assert received is event
        assert received.type == "session_status_changed"
        assert received.to_dict() == {
            "type": "session_status_changed",
            "data": {
                "session_id": "sess-1",
                "task_id": "task-1",
                "new_status": "finished",
            },
        }

    async def test_delivers_event_to_multiple_subscribers(self, bus: EventBus) -> None:
        q1 = bus.subscribe()
        q2 = bus.subscribe()
        event = SessionStatusChanged(
            session_id="sess-1", task_id="task-1", new_status="running"
        )

        await bus.publish(event)

        assert q1.get_nowait() is event
        assert q2.get_nowait() is event

    async def test_publish_with_no_subscribers(self, bus: EventBus) -> None:
        event = SessionStatusChanged(
            session_id="sess-1", task_id="task-1", new_status="finished"
        )
        # Should not raise
        await bus.publish(event)

    async def test_publish_drops_event_on_full_queue(self, bus: EventBus) -> None:
        queue = asyncio.Queue(maxsize=1)
        bus._subscribers.append(queue)

        e1 = SessionStatusChanged(session_id="s1", task_id="t1", new_status="running")
        e2 = SessionStatusChanged(session_id="s2", task_id="t2", new_status="finished")

        await bus.publish(e1)
        # Queue is now full; second publish should not raise
        await bus.publish(e2)

        assert queue.get_nowait() is e1
        assert queue.empty()


class TestEventBusUnsubscribe:
    async def test_unsubscribed_queue_receives_no_events(self, bus: EventBus) -> None:
        queue = bus.subscribe()
        bus.unsubscribe(queue)

        event = SessionStatusChanged(
            session_id="sess-1", task_id="task-1", new_status="finished"
        )
        await bus.publish(event)

        assert queue.empty()

    async def test_unsubscribe_unknown_queue_is_noop(self, bus: EventBus) -> None:
        unknown_queue: asyncio.Queue = asyncio.Queue()
        # Should not raise
        bus.unsubscribe(unknown_queue)
