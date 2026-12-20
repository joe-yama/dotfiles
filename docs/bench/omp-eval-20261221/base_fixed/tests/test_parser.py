from datetime import date
from pathlib import Path
from inventory.parser import parse, split_line

SAMPLE = (Path(__file__).parent / "sample.csv").read_text()


def test_split_quoted():
    assert split_line('1,"a, b",3') == ["1", "a, b", "3"]


def test_split_doubled_quote():
    assert split_line('"The ""Best"" Gizmo",x') == ['The "Best" Gizmo', "x"]


def test_parse_sample():
    orders = parse(SAMPLE)
    assert len(orders) == 4
    assert orders[1].name == "Gadget, deluxe"
    assert orders[0].date == date(2026, 1, 15)
