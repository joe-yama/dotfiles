import json
from inventory.__main__ import main

CSV = '''order_id,sku,name,qty,unit_price,date
1,A-1,Widget,2,3.50,2026-01-15
2,B-7,"Gadget, deluxe",1,20.00,2026-02-03
3,A-1,Widget,4,3.50,2026-02-20
4,C-3,Gizmo,3,1.25,2026-03-01
'''

def run(tmp_path, capsys, *args):
    p = tmp_path / "o.csv"; p.write_text(CSV)
    assert main(["report", str(p), *args]) in (0, None)
    return capsys.readouterr().out

def test_text_default_unchanged(tmp_path, capsys):
    assert run(tmp_path, capsys).startswith("orders: 4\nrevenue: 44.75\ntop:\n  A-1 21.00\n")

def test_json(tmp_path, capsys):
    d = json.loads(run(tmp_path, capsys, "--format", "json", "--top", "2"))
    assert d["orders"] == 4 and abs(d["revenue"] - 44.75) < 1e-9
    assert d["top"] == [{"sku": "A-1", "revenue": 21.0}, {"sku": "B-7", "revenue": 20.0}]

def test_since(tmp_path, capsys):
    d = json.loads(run(tmp_path, capsys, "--format", "json", "--since", "2026-02-03"))
    assert d["orders"] == 3 and abs(d["revenue"] - 37.75) < 1e-9

def test_since_text(tmp_path, capsys):
    assert run(tmp_path, capsys, "--since", "2026-03-01").startswith("orders: 1\nrevenue: 3.75\n")
