"""Append-only journal.

Every record is one line: the CRC-32 of the payload as exactly 8 lowercase hex digits, one
space, the payload (compact JSON, UTF-8), and a newline.

`replay(data)` returns the records up to the first damaged line and ignores everything after
it. A last line without its newline is a torn write: it counts as damaged even if its checksum
is right. An empty line is damaged too.
"""
import json
import zlib


def encode(record: dict) -> bytes:
    payload = json.dumps(record, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return f"{zlib.crc32(payload):08x} ".encode("ascii") + payload + b"\n"


def replay(data: bytes) -> list[dict]:
    out = []
    for line in data.split(b"\n")[:-1]:
        if not line:
            break
        crc, sep, payload = line.partition(b" ")
        if not sep or crc != f"{zlib.crc32(payload):08x}".encode("ascii"):
            break
        out.append(json.loads(payload))
    return out
