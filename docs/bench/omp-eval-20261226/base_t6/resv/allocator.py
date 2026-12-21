"""会議室の割り当て。

- 予約は `priority` の大きい順、同じなら `requests` に現れた順に処理する。
- 予約時間は半開区間 `[start, end)`。同じ部屋の重なる予約は許さない (重なりの判定は `overlaps`)。
- 入れられる部屋が複数あれば番号の最も小さい部屋に入れる。どこにも入らなければ待ちリストに載せる。
- 待ちリスト `waitlist` は処理した順に並ぶ。
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Request:
    id: str
    start: int
    end: int
    priority: int = 0


@dataclass
class Allocation:
    assigned: dict[str, int] = field(default_factory=dict)   # 予約 id -> 部屋番号 (0 始まり)
    waitlist: list[str] = field(default_factory=list)


def overlaps(a: Request, b: Request) -> bool:
    return a.start < b.end and b.start < a.end


def allocate(requests: list[Request], n_rooms: int) -> Allocation:
    ids = [r.id for r in requests]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate request id")
    for r in requests:
        if r.end < r.start:
            raise ValueError(f"{r.id}: end is before start")
    rooms: list[list[Request]] = [[] for _ in range(n_rooms)]
    out = Allocation()
    pending = list(requests)
    while pending:
        best = pending[0]
        for r in pending:
            if r.priority > best.priority:
                best = r
        pending.remove(best)
        for number, booked in enumerate(rooms):
            if not any(overlaps(best, b) for b in booked):
                booked.append(best)
                out.assigned[best.id] = number
                break
        else:
            out.waitlist.append(best.id)
    return out
