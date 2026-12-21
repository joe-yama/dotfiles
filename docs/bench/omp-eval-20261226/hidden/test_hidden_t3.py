from inventory.parser import parse
from inventory import report

CSV = '''order_id,sku,name,qty,unit_price,date
1,A-1,Widget,2,3.50,2026-01-15
2,B-7,Gadget,1,20.00,2026-02-03
3,A-1,Widget,4,3.50,2026-02-20
4,C-3,Gizmo,3,1.25,2025-12-31
'''

def test_monthly():
    m = report.monthly_revenue(parse(CSV))
    assert list(m.items()) == [("2025-12", 3.75), ("2026-01", 7.0), ("2026-02", 34.0)]

def test_monthly_empty():
    assert report.monthly_revenue([]) == {}

def test_render_has_monthly_section():
    out = report.render_text(parse(CSV))
    assert out.startswith("orders: 4\n")
    assert "monthly:\n  2025-12 3.75\n  2026-01 7.00\n  2026-02 34.00\n" in out
