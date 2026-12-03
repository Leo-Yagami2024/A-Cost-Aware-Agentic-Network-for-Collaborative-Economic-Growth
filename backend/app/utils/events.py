import asyncio
import json
from typing import Any


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[int, list[asyncio.Queue]] = {}

    def subscribe(self, entity_id: int) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=50)
        self._subscribers.setdefault(entity_id, []).append(q)
        return q

    def unsubscribe(self, entity_id: int, q: asyncio.Queue) -> None:
        subs = self._subscribers.get(entity_id, [])
        if q in subs:
            subs.remove(q)

    def publish(self, entity_id: int, event_type: str, data: dict[str, Any]) -> None:
        payload = json.dumps({"type": event_type, "data": data})
        for q in list(self._subscribers.get(entity_id, [])):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass


event_bus = EventBus()
