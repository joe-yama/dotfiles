import pytest

from taskq.backoff import delay
from taskq.graph import CycleError, Graph
from taskq.heap import StableQueue
from taskq.journal import encode, replay
from taskq.limiter import TokenBucket
from taskq.runner import Task, run


def test_backoff_first_wait_is_base():
    assert delay(1, base=0.5) == 0.5


def test_bucket_starts_full_and_refills():
    b = TokenBucket(rate=2, burst=2)
    assert b.try_take(0) and b.try_take(0) and not b.try_take(0)
    assert b.try_take(0.5)


def test_queue_order():
    q = StableQueue()
    q.push("a"); q.push("b", 5); q.push("c")
    assert [q.pop(), q.pop(), q.pop()] == ["b", "a", "c"]


def test_queue_len_after_remove():
    q = StableQueue()
    q.push("a"); q.push("b")
    assert q.remove("a")
    assert len(q) == 1


def test_graph_order_and_cycle():
    g = Graph()
    g.add("a"); g.add("b", ["a"]); g.add("c", ["b"])
    assert g.order() == ["a", "b", "c"]
    g = Graph()
    g.add("a", ["b"]); g.add("b", ["a"])
    with pytest.raises(CycleError):
        g.order()


def test_journal_roundtrip():
    recs = [{"id": "a", "n": 1}, {"id": "b", "名前": "倉庫"}]
    assert replay(b"".join(encode(r) for r in recs)) == recs


def test_run_retry_then_ok():
    assert run([Task("a", failures=1)]) == [
        (0.0, "a", "start"), (1.0, "a", "fail"), (2.0, "a", "start"), (3.0, "a", "ok")]


def test_run_dead_after_max_attempts():
    ev = run([Task("a", failures=9, max_attempts=2)])
    assert [e[2] for e in ev] == ["start", "fail", "start", "fail", "dead"]
