import asyncio
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Set


class LiveEventBroker:
    """Thread-safe in-memory SSE pub/sub broker scoped by organization_id."""

    def __init__(self) -> None:
        self._subscribers: Dict[str, Set[asyncio.Queue]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, organization_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers[organization_id].add(queue)
        return queue

    def unsubscribe(self, organization_id: str, queue: asyncio.Queue) -> None:
        subs = self._subscribers.get(organization_id)
        if subs:
            subs.discard(queue)
            if not subs:
                self._subscribers.pop(organization_id, None)

    def active_organization_ids(self) -> list[str]:
        return [org_id for org_id, subs in self._subscribers.items() if subs]

    def publish(self, organization_id: str, event_type: str, data: Dict[str, Any]) -> None:
        """Publish an event to all active SSE subscribers for an organization."""
        subs = list(self._subscribers.get(organization_id, ()))
        if not subs:
            return

        payload = json.dumps(
            {
                "type": event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **data,
            }
        )

        def _enqueue() -> None:
            for q in subs:
                if q.full():
                    try:
                        q.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                try:
                    q.put_nowait(payload)
                except asyncio.QueueFull:
                    pass

        try:
            running_loop = asyncio.get_running_loop()
            running_loop.call_soon(_enqueue)
        except RuntimeError:
            if self._loop and self._loop.is_running():
                self._loop.call_soon_threadsafe(_enqueue)


live_broker = LiveEventBroker()
