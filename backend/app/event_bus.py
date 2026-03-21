"""インプロセス非同期イベントバス。

asyncio.Queueベースの Pub/Sub 機構を提供する。
hooks routerがイベントを発行し、WebSocket /ws/events がフロントエンドに配信する。
外部依存（Redis等）は不要。
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """イベント基底クラス。"""

    type: str

    def to_dict(self) -> dict[str, Any]:
        raise NotImplementedError


@dataclass
class SessionStatusChanged(Event):
    """セッションのステータスが変更された際に発火するイベント。"""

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
    """タスク作成セッション経由でタスクが作成された際に発火するイベント。"""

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
    """asyncio.Queueを使ったインプロセス非同期イベントバス。"""

    def __init__(self) -> None:
        self._subscribers: list[asyncio.Queue[Event]] = []

    def subscribe(self) -> asyncio.Queue[Event]:
        """購読者を追加し、専用のキューを返す。"""
        queue: asyncio.Queue[Event] = asyncio.Queue()
        self._subscribers.append(queue)
        logger.debug("EventBus: subscriber added (total: %d)", len(self._subscribers))
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Event]) -> None:
        """購読者を解除する。"""
        try:
            self._subscribers.remove(queue)
            logger.debug(
                "EventBus: subscriber removed (total: %d)", len(self._subscribers)
            )
        except ValueError:
            pass

    async def publish(self, event: Event) -> None:
        """全購読者にイベントを配信する。キュー満杯時はドロップしてWARNINGログ。"""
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


# モジュールレベルシングルトン（FastAPI lifespanでのセットアップ不要）
event_bus = EventBus()
