import argparse
import sys
from pathlib import Path

from .parser import parse
from .report import render_text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="inventory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("report", help="summarise an orders CSV")
    rp.add_argument("path")
    rp.add_argument("--top", type=int, default=3)
    a = ap.parse_args(argv)
    orders = parse(Path(a.path).read_text(encoding="utf-8"))
    sys.stdout.write(render_text(orders, a.top))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
