"""Planting a fault in a copy of a file, and restoring it."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import common

PAPERS = common.config()["papers"]
IDS = [p["name"] for p in PAPERS]


@contextmanager
def planted(path: Path, old: str | bytes, new: str | bytes):
    """Replace the first `old` in the file with `new`, and put the original bytes back after."""
    original = path.read_bytes()
    old_b = old.encode() if isinstance(old, str) else old
    new_b = new.encode() if isinstance(new, str) else new
    assert old_b in original, f"nothing to plant over in {path.name}: {old_b[:80]!r}"
    path.write_bytes(original.replace(old_b, new_b, 1))
    try:
        yield
    finally:
        path.write_bytes(original)


def has(problems: list[str], phrase: str) -> bool:
    return any(phrase in p for p in problems)
