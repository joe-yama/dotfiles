from datetime import date
from inventory.parser import parse, split_line
from inventory.report import revenue_by_sku, top_skus, render_text

CSV = '''order_id,sku,name,qty,unit_price,date
# comment
10,Z-9,"Say ""hi"", world",2,1.00,2026-12-05
11,Y-1,,1,5.00,2026-11-30
12,Z-9,"plain",3,1.00,2026-04-09
'''

def test_trailing_empty_fields():
    assert split_line("a,,") == ["a", "", ""]
    assert split_line('""') == [""]

def test_quotes_and_commas():
    assert split_line('"Say ""hi"", world",2') == ['Say "hi", world', "2"]

def test_parse_dates_and_empty_name():
    o = parse(CSV)
    assert [x.date for x in o] == [date(2026, 12, 5), date(2026, 11, 30), date(2026, 4, 9)]
    assert o[1].name == ""

def test_revenue_and_top_desc():
    o = parse(CSV)
    assert revenue_by_sku(o) == {"Z-9": 5.0, "Y-1": 5.0}
    assert top_skus(o, 1)[0][1] == 5.0
    assert [s for s, _ in top_skus(o, 5)] in (["Y-1", "Z-9"], ["Z-9", "Y-1"])

def test_render():
    assert render_text(parse(CSV)).startswith("orders: 3\nrevenue: 10.00\ntop:\n")
