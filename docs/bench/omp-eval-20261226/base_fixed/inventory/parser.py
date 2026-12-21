"""Parse order CSV files.

Format (header required):
    order_id,sku,name,qty,unit_price,date
Fields may be double-quoted; a quoted field can contain commas and doubled quotes ("").
Blank lines and lines starting with '#' are ignored.
"""
from dataclasses import dataclass
from datetime import date


@dataclass
class Order:
    order_id: str
    sku: str
    name: str
    qty: int
    unit_price: float
    date: date

    @property
    def total(self) -> float:
        return self.qty * self.unit_price


def split_line(line: str) -> list[str]:
    fields, cur, quoted = [], "", False
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == '"':
            if quoted and i + 1 < len(line) and line[i + 1] == '"':
                cur += '"'
                i += 1
            else:
                quoted = not quoted
        elif ch == "," and not quoted:
            fields.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    fields.append(cur)
    return fields


def parse(text: str) -> list[Order]:
    lines = [l for l in text.splitlines() if l.strip() and not l.startswith("#")]
    header = split_line(lines[0])
    orders = []
    for line in lines[1:]:
        row = dict(zip(header, split_line(line)))
        y, m, d = (int(x) for x in row["date"].split("-"))
        orders.append(Order(row["order_id"], row["sku"], row["name"], int(row["qty"]),
                            float(row["unit_price"]), date(y, m, d)))
    return orders
