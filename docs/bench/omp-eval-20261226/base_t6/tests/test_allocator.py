import pytest

from resv.allocator import Request, allocate


def test_lowest_room_first():
    a = allocate([Request("a", 9, 10), Request("b", 9, 11), Request("c", 10, 12)], 2)
    assert a.assigned == {"a": 0, "b": 1, "c": 0}
    assert a.waitlist == []


def test_priority_wins():
    a = allocate([Request("a", 9, 10), Request("b", 9, 10, priority=1)], 1)
    assert a.assigned == {"b": 0}
    assert a.waitlist == ["a"]


def test_bad_input():
    with pytest.raises(ValueError):
        allocate([Request("a", 1, 2), Request("a", 3, 4)], 1)
    with pytest.raises(ValueError):
        allocate([Request("a", 5, 2)], 1)
