from bisect import bisect_left, insort
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Request:
    id: str
    start: int
    end: int
    priority: int = 0


def overlaps(a, b):
    return a.start < b.end and b.start < a.end


class _Room:
    """正の長さの予約は互いに重ならないので start 順 = end 順。長さ 0 の予約 (点) は別に持つ。"""
    def __init__(self):
        self.starts, self.ends, self.points = [], [], []

    def fits(self, r):
        # 正の長さの予約 b と重なる <=> b.start < r.end and r.start < b.end
        i = bisect_left(self.starts, r.end) - 1   # start < r.end の最後
        if i >= 0 and self.ends[i] > r.start:
            return False
        if r.end > r.start:                       # 点 p と重なる <=> r.start < p < r.end
            j = bisect_left(self.points, r.start + 1)
            if j < len(self.points) and self.points[j] < r.end:
                return False
        return True

    def add(self, r):
        if r.start == r.end:
            insort(self.points, r.start)
        else:
            i = bisect_left(self.starts, r.start)
            self.starts.insert(i, r.start); self.ends.insert(i, r.end)

    def drop(self, r):
        if r.start == r.end:
            del self.points[bisect_left(self.points, r.start)]
        else:
            i = bisect_left(self.starts, r.start)
            del self.starts[i], self.ends[i]


@dataclass
class Allocation:
    assigned: dict = field(default_factory=dict)
    waitlist: list = field(default_factory=list)
    _req: dict = field(default_factory=dict, repr=False, compare=False)
    _rooms: list = field(default_factory=list, repr=False, compare=False)

    def cancel(self, id):
        if id not in self.assigned:
            if id in self.waitlist:
                self.waitlist.remove(id); return []
            raise KeyError(id)
        n = self.assigned.pop(id); room = self._rooms[n]; room.drop(self._req[id])
        placed, rest = [], []
        for w in self.waitlist:
            r = self._req[w]
            if room.fits(r):
                room.add(r); self.assigned[w] = n; placed.append(w)
            else:
                rest.append(w)
        self.waitlist[:] = rest
        return placed


def allocate(requests, n_rooms):
    req = {r.id: r for r in requests}
    if len(req) != len(requests):
        raise ValueError("duplicate request id")
    for r in requests:
        if r.end < r.start:
            raise ValueError(r.id)
    out = Allocation(_req=req, _rooms=[_Room() for _ in range(n_rooms)])
    for r in sorted(requests, key=lambda r: -r.priority):
        for n, room in enumerate(out._rooms):
            if room.fits(r):
                room.add(r); out.assigned[r.id] = n; break
        else:
            out.waitlist.append(r.id)
    return out
