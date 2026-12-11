"""Bounded-memory readers for the S3-C verifier and summarizer (no scientific calculation here)."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any, Iterator

CHUNK = 1 << 20
MARKER = ',"records":['


def iter_jsonl(path) -> Iterator[Any]:
    """One JSON value per line; only the current line is held."""
    with open(path, "rb") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def file_sha256(path) -> tuple[str, int]:
    digest, size = sha256(), 0
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(CHUNK)
            if not chunk:
                return digest.hexdigest(), size
            digest.update(chunk)
            size += len(chunk)


def read_seal(path) -> tuple[dict, Iterator[dict], dict]:
    """Return (header, record iterator, trailer holder). The trailer dict is filled once the iterator is exhausted."""
    handle = open(path, "r", encoding="utf-8", newline="")
    buf = ""
    while MARKER not in buf:
        more = handle.read(CHUNK)
        if not more:
            raise ValueError("decision seal has no records array")
        buf += more
    idx = buf.index(MARKER)
    header = json.loads(buf[:idx] + "}")
    trailer: dict = {}
    decoder = json.JSONDecoder()

    def records() -> Iterator[dict]:
        nonlocal buf
        buf = buf[idx + len(MARKER):]
        pos = 0
        try:
            while True:
                while True:
                    if pos >= len(buf):
                        more = handle.read(CHUNK)
                        if not more:
                            raise ValueError("decision seal ended inside the records array")
                        buf, pos = buf[pos:] + more, 0
                        continue
                    if buf[pos] == ",":
                        pos += 1
                        continue
                    break
                if buf[pos] == "]":
                    break
                while True:
                    try:
                        obj, end = decoder.raw_decode(buf, pos)
                        break
                    except json.JSONDecodeError:
                        more = handle.read(CHUNK)
                        if not more:
                            raise ValueError("decision seal record is incomplete")
                        buf, pos = buf[pos:] + more, 0
                yield obj
                pos = end
            rest = buf[pos + 1:] + handle.read()
            trailer.update(json.loads("{" + rest.lstrip(",")))
        finally:
            handle.close()
    return header, records(), trailer
