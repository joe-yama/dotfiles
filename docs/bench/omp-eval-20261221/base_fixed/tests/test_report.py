from pathlib import Path
from inventory.parser import parse
from inventory.report import revenue_by_sku, top_skus

SAMPLE = (Path(__file__).parent / "sample.csv").read_text()


def test_revenue():
    assert revenue_by_sku(parse(SAMPLE)) == {"A-1": 21.0, "B-7": 20.0, "C-3": 3.75}


def test_top():
    assert top_skus(parse(SAMPLE), 2) == [("A-1", 21.0), ("B-7", 20.0)]
