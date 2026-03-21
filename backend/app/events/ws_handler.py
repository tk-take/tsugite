"""WebSocket /ws/events ハンドラ。

EventBusのイベントをフロントエンドにリアルタイム配信する。
接続時にキューを購読し、切断時に購読解除する。
"""

import json
import logging

from fastapi import WebSocket, WebSocketDisconnect

from app.event_bus import event_bus

logger = logging.getLogger(__name__)


async def events_ws_handler(websocket: WebSocket) -> None:
    """EventBusからイベントを受け取り、JSON形式でWebSocketに送信する。"""
    await websocket.accept()
    queue = event_bus.subscribe()

    try:
        while True:
            event = await queue.get()
            try:
                await websocket.send_text(json.dumps(event.to_dict()))
            except Exception:
                break
    except WebSocketDisconnect:
        pass
    finally:
        event_bus.unsubscribe(queue)
        logger.debug("WebSocket events client disconnected")
