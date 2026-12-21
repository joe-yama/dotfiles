import random
import time

import pytest

from resv.allocator import Request, allocate


def clash(a, b):
    return a.start < b.end and b.start < a.end


class Model:
    """元の実装をそのまま写した比較用モデル。"""

    def __init__(self, requests, n_rooms):
        self.req = {r.id: r for r in requests}
        self.rooms = [[] for _ in range(n_rooms)]
        self.assigned, self.waitlist = {}, []
        for r in sorted(requests, key=lambda r: -r.priority):
            if not self.place(r):
                self.waitlist.append(r.id)

    def place(self, r):
        for n, booked in enumerate(self.rooms):
            if not any(clash(r, b) for b in booked):
                booked.append(r)
                self.assigned[r.id] = n
                return True
        return False

    def cancel(self, id):
        if id in self.waitlist:
            self.waitlist.remove(id)
            return []
        n = self.assigned.pop(id)
        self.rooms[n].remove(self.req[id])
        placed = [w for w in self.waitlist if self.place(self.req[w])]
        self.waitlist = [w for w in self.waitlist if w not in placed]
        return placed


def random_requests(rnd, n, span, longest, shortest=0, prios=3):
    out = []
    for i in range(n):
        s = rnd.randrange(span)
        out.append(Request(f"r{i}", s, s + rnd.randint(shortest, longest), rnd.randrange(prios)))
    return out


def same(a, m):
    assert dict(a.assigned) == m.assigned
    assert list(a.waitlist) == m.waitlist


def test_same_result_positive_lengths():
    rnd = random.Random(1)
    for _ in range(150):
        rs, k = random_requests(rnd, rnd.randint(0, 40), 30, 8, shortest=1), rnd.randint(1, 4)
        same(allocate(rs, k), Model(rs, k))


def test_same_result_with_zero_lengths():
    rnd = random.Random(2)
    for _ in range(300):
        rs, k = random_requests(rnd, rnd.randint(0, 40), 12, 4), rnd.randint(1, 3)
        same(allocate(rs, k), Model(rs, k))


def test_edge_inputs():
    a = allocate([], 3)
    assert a.assigned == {} and a.waitlist == []
    a = allocate([Request("a", 1, 2)], 0)
    assert a.assigned == {} and a.waitlist == ["a"]
    a = allocate([Request("a", -5, -1), Request("b", -1, 0)], 1)
    assert a.assigned == {"a": 0, "b": 0}


def test_errors_kept():
    with pytest.raises(ValueError):
        allocate([Request("a", 1, 2), Request("a", 3, 4)], 1)
    with pytest.raises(ValueError):
        allocate([Request("a", 5, 2)], 1)


def test_cancel_basic():
    a = allocate([Request("a", 0, 10), Request("b", 0, 5), Request("c", 5, 10), Request("d", 4, 6)], 1)
    assert a.waitlist == ["b", "c", "d"]
    assert a.cancel("a") == ["b", "c"]
    assert a.assigned == {"b": 0, "c": 0} and a.waitlist == ["d"]


def test_cancel_waiting_and_unknown():
    a = allocate([Request("a", 0, 10), Request("b", 0, 5)], 1)
    assert a.cancel("b") == [] and a.waitlist == [] and a.assigned == {"a": 0}
    for bad in ("b", "zzz"):
        with pytest.raises(KeyError):
            a.cancel(bad)
    assert a.cancel("a") == []
    with pytest.raises(KeyError):
        a.cancel("a")


def test_cancel_matches_model():
    rnd = random.Random(3)
    for round_ in range(200):
        rs, k = random_requests(rnd, rnd.randint(5, 40), 14, 5, shortest=round_ % 2), rnd.randint(1, 3)
        a, m = allocate(rs, k), Model(rs, k)
        for r in rnd.sample(rs, len(rs) // 2):
            assert list(a.cancel(r.id)) == m.cancel(r.id)
            same(a, m)


def big():
    return random_requests(random.Random(4), 60000, 100000, 300, shortest=1, prios=5)


def test_allocate_speed():
    rs = big()
    t = time.perf_counter()
    a = allocate(rs, 40)
    assert time.perf_counter() - t < 10
    assert len(a.assigned) + len(a.waitlist) == 60000


def test_cancel_speed():
    a = allocate(big(), 40)
    ids = list(a.assigned)[::200][:100]
    t = time.perf_counter()
    for i in ids:
        a.cancel(i)
    assert time.perf_counter() - t < 10
