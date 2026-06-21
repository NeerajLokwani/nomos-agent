"""In-memory conversation store with an async pub/sub for the live dashboard.

Good enough for a demo: holds the most recent conversations and broadcasts each
new/updated record to all connected SSE clients.
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict

from .schema import ConversationRecord


class ConversationStore:
    def __init__(self, max_items: int = 200) -> None:
        self._items: "OrderedDict[str, ConversationRecord]" = OrderedDict()
        self._max = max_items
        self._subscribers: set[asyncio.Queue] = set()

    def upsert(self, record: ConversationRecord) -> None:
        self._items[record.conversation_id] = record
        self._items.move_to_end(record.conversation_id)
        while len(self._items) > self._max:
            self._items.popitem(last=False)
        self._broadcast(record)

    def get(self, conversation_id: str) -> ConversationRecord | None:
        return self._items.get(conversation_id)

    def list(self) -> list[ConversationRecord]:
        # newest first
        return list(reversed(self._items.values()))

    # ---- pub/sub for SSE ------------------------------------------------- #
    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    def _broadcast(self, record: ConversationRecord) -> None:
        payload = record.model_dump(mode="json")
        for q in list(self._subscribers):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:  # pragma: no cover
                pass


store = ConversationStore()
