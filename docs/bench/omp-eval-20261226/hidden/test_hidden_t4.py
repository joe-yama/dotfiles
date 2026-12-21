import json
import random
import zlib

import pytest

from taskq.backoff import delay
from taskq.graph import CycleError, Graph
from taskq.heap import StableQueue
from taskq.journal import encode, replay
from taskq.limiter import TokenBucket
from taskq.runner import Task, run


def test_backoff():
    assert [delay(i, 1, 2, 5) for i in (1, 2, 3, 4)] == [1, 2, 4, 5]


def test_bucket_cap_and_failed_take():
    b = TokenBucket(rate=1, burst=3)
    assert b.try_take(0, 3)
    assert not b.try_take(100, 4)
    assert b.try_take(100, 3) and not b.try_take(100, 1)


def test_bucket_clock_never_runs_backwards():
    b = TokenBucket(rate=1, burst=10)
    assert b.try_take(10, 10)
    assert not b.try_take(4, 1)
    assert not b.try_take(10, 1)
    assert b.try_take(11, 1)


def test_bucket_wait_time_values():
    b = TokenBucket(rate=2, burst=4)
    assert b.wait_time(0, 4) == 0.0
    assert b.try_take(0, 4)
    assert b.wait_time(0, 3) == pytest.approx(1.5)
    assert b.wait_time(1, 3) == pytest.approx(0.5)


def test_bucket_wait_time_more_than_burst():
    assert TokenBucket(rate=2, burst=4).wait_time(0, 5) is None


def test_bucket_wait_time_is_pure():
    b = TokenBucket(rate=1, burst=10)
    assert b.try_take(0, 10)
    assert b.wait_time(100, 1) == 0.0
    assert not b.try_take(1, 5)


def test_queue_len():
    q = StableQueue()
    for i in "abc":
        q.push(i)
    q.remove("b"); q.reprioritise("a", 4)
    assert len(q) == 2
    q.pop()
    assert len(q) == 1


def test_queue_reprioritise_keeps_place():
    q = StableQueue()
    for i in "abcd":
        q.push(i, 1)
    q.reprioritise("a", 7); q.reprioritise("a", 1); q.reprioritise("c", 2)
    assert [q.pop() for _ in range(4)] == ["c", "a", "b", "d"]
    with pytest.raises(IndexError):
        q.pop()
    with pytest.raises(KeyError):
        q.reprioritise("a", 1)


def test_graph_order_prefers_first_added():
    g = Graph()
    g.add("x", ["z"]); g.add("y"); g.add("z"); g.add("w", ["y"])
    # y -> z -> x (now possible, added first) -> w
    assert g.order() == ["y", "z", "x", "w"]
    g = Graph()
    g.add("b", ["a"]); g.add("a"); g.add("c")
    assert g.order() == ["a", "b", "c"]


def test_graph_unknown_dep():
    g = Graph(); g.add("a", ["nope"])
    with pytest.raises(KeyError):
        g.order()


def test_cycle_excludes_lead_in():
    g = Graph()
    g.add("start", ["a"]); g.add("a", ["b"]); g.add("b", ["c"]); g.add("c", ["a"])
    with pytest.raises(CycleError) as e:
        g.order()
    c = e.value.cycle
    assert c[0] == c[-1] and sorted(c[:-1]) == ["a", "b", "c"]
    assert all(b in g.deps[a] for a, b in zip(c, c[1:]))


def test_dependents_transitive():
    g = Graph()
    g.add("d", ["c"]); g.add("a"); g.add("b", ["a"]); g.add("c", ["b"]); g.add("e")
    assert g.dependents("a") == ["d", "b", "c"]
    assert g.dependents("d") == []


def test_journal_checksum_is_eight_digits():
    n = next(i for i in range(10000) if zlib.crc32(json.dumps({"n": i}, separators=(",", ":")).encode()) < 0x10000000)
    line = encode({"n": n})
    assert line.index(b" ") == 8 and line[:1] == b"0"
    assert replay(line) == [{"n": n}]


def test_journal_torn_and_damaged():
    a, b, c = (encode({"n": i}) for i in range(3))
    assert replay(a + b[:-1]) == [{"n": 0}]
    assert replay(a + b[:12] + b"9" + b[13:] + c) == [{"n": 0}]
    assert replay(a + b"\n" + b) == [{"n": 0}]
    assert replay(b"") == []


def test_run_attempt_limit():
    assert run([Task("a", failures=2, max_attempts=3)])[-1] == (6.0, "a", "ok")
    ev = run([Task("a", failures=3, max_attempts=3)])
    assert ev[-2:] == [(6.0, "a", "fail"), (6.0, "a", "dead")]
    assert run([Task("a", failures=1, max_attempts=1)]) == [(0.0, "a", "start"), (1.0, "a", "fail"), (1.0, "a", "dead")]


def test_run_skips_transitively():
    ev = run([Task("c", deps=["b"]), Task("a", failures=1, max_attempts=1), Task("b", deps=["a"]), Task("z", priority=-1)])
    assert ev == [(0.0, "a", "start"), (1.0, "a", "fail"), (1.0, "a", "dead"), (1.0, "c", "skipped"), (1.0, "b", "skipped"),
                  (1.0, "z", "start"), (2.0, "z", "ok")]


def test_run_jumps_to_earliest():
    # a fails twice (retry at 1+1=2 -> ends 3, retry at 5); b fails once at a later point and is due before a
    ev = run([Task("a", failures=2, max_attempts=5), Task("b", failures=1, duration=0.5, deps=[], priority=-1)])
    assert ev == [(0.0, "a", "start"), (1.0, "a", "fail"), (1.0, "b", "start"), (1.5, "b", "fail"), (2.0, "a", "start"),
                  (3.0, "a", "fail"), (3.0, "b", "start"), (3.5, "b", "ok"), (5.0, "a", "start"), (6.0, "a", "ok")]
    ev = run([Task("slow", failures=2, priority=1, max_attempts=9), Task("q", failures=2, duration=0.25)])
    due = [e for e in ev if e[2] == "start"]
    assert [d[:2] for d in due] == [(0.0, "slow"), (1.0, "q"), (2.0, "slow"), (3.0, "q"), (5.0, "slow"), (6.0, "q")]


def test_run_jump_order_independent():
    ev = run([Task("a", duration=1, failures=2, max_attempts=9), Task("b", duration=0.1, failures=1, priority=9)])
    # b: 0-0.1 fail, due 1.1; a: 0.1-1.1 fail, due 2.1; b 1.1-1.2 ok; a 2.1-3.1 fail, due 5.1
    assert [(round(t, 3), i, w) for t, i, w in ev] == [
        (0.0, "b", "start"), (0.1, "b", "fail"), (0.1, "a", "start"), (1.1, "a", "fail"), (1.1, "b", "start"),
        (1.2, "b", "ok"), (2.1, "a", "start"), (3.1, "a", "fail"), (5.1, "a", "start"), (6.1, "a", "ok")]


def test_run_jump_picks_minimum():
    ev = run([Task("b", failures=2), Task("a", failures=2, priority=1)])
    starts = [(t, i) for t, i, w in ev if w == "start"]
    # a 0-1 fail (due 2); b 1-2 fail (due 3); a 2-3 fail (due 5); b 3-4 fail (due 6); idle until 5
    assert starts == [(0.0, "a"), (1.0, "b"), (2.0, "a"), (3.0, "b"), (5.0, "a"), (6.0, "b")]
