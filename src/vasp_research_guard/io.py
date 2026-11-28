"""Streaming snapshot reader: record evidence without exposing local paths."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Callable


def scan_file(path: Path, consume: Callable[[str, int], None]) -> dict:
    result = {
        "name": path.name, "present": False, "readable": False, "size_bytes": None,
        "sha256": None, "stable_during_read": None, "ends_with_newline": None,
        "decoding_replacements": False, "contains_nul": False, "error": None,
    }
    digest = hashlib.sha256()
    byte_count = 0
    last_byte = b""
    try:
        with path.open("rb") as handle:
            result["present"] = True
            before = os.fstat(handle.fileno())
            if not os.path.isfile(path):
                raise OSError("not a regular file")
            for line_no, raw in enumerate(handle, 1):
                digest.update(raw)
                byte_count += len(raw)
                last_byte = raw[-1:]
                text = raw.decode("utf-8", errors="replace")
                result["decoding_replacements"] |= "\ufffd" in text
                result["contains_nul"] |= b"\x00" in raw
                consume(text.rstrip("\r\n"), line_no)
            after = os.fstat(handle.fileno())
            path_after = path.stat()
            fingerprint = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
            stable = fingerprint(before) == fingerprint(after) == fingerprint(path_after)
            result.update(
                readable=True, size_bytes=byte_count, sha256=digest.hexdigest(),
                stable_during_read=stable and byte_count == after.st_size,
                ends_with_newline=(last_byte == b"\n") if byte_count else None,
            )
    except FileNotFoundError:
        result["error"] = "missing"
    except (OSError, UnicodeError):
        result["error"] = "unreadable_or_changed"
    return result
