"""Stable priority queue.

Higher `priority` comes out first; equal priorities come out in the order they were pushed.
`remove(id)` drops an entry and returns whether it was present. `reprioritise(id, priority)`
changes the priority but keeps the entry's original place in the push order. `len()` counts
the entries that can still be popped. Popping an empty queue raises IndexError; pushing an id
that is already queued raises ValueError.
"""
import heapq


class StableQueue:
    def __init__(self):
        self._heap = []      # [-priority, seq, id, alive]
        self._entries = {}
        self._seq = 0

    def __len__(self) -> int:
        return len(self._entries)

    def push(self, id: str, priority: int = 0) -> None:
        if id in self._entries:
            raise ValueError(f"{id} is already queued")
        entry = [-priority, self._seq, id, True]
        self._seq += 1
        self._entries[id] = entry
        heapq.heappush(self._heap, entry)

    def remove(self, id: str) -> bool:
        entry = self._entries.pop(id, None)
        if entry is None:
            return False
        entry[3] = False
        return True

    def reprioritise(self, id: str, priority: int) -> None:
        old = self._entries.get(id)
        if old is None:
            raise KeyError(id)
        old[3] = False
        entry = [-priority, old[1], id, True]
        self._entries[id] = entry
        heapq.heappush(self._heap, entry)

    def pop(self) -> str:
        while self._heap:
            _, _, id, alive = heapq.heappop(self._heap)
            if alive:
                del self._entries[id]
                return id
        raise IndexError("pop from an empty queue")
