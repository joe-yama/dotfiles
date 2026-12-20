from collections import defaultdict
from .parser import Order


def revenue_by_sku(orders: list[Order]) -> dict[str, float]:
    out: dict[str, float] = defaultdict(float)
    for o in orders:
        out[o.sku] += o.total
    return dict(out)


def top_skus(orders: list[Order], n: int = 3) -> list[tuple[str, float]]:
    rev = revenue_by_sku(orders)
    return sorted(rev.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def render_text(orders: list[Order], n: int = 3) -> str:
    lines = [f"orders: {len(orders)}", f"revenue: {sum(o.total for o in orders):.2f}", "top:"]
    for sku, amount in top_skus(orders, n):
        lines.append(f"  {sku} {amount:.2f}")
    return "\n".join(lines) + "\n"
