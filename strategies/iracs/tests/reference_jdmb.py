"""Independent SV-15 reference implementation, written from SM-1 to SM-16.

This file intentionally imports no IRACS production resampler or hash helper.
"""

import argparse
import hashlib
import json
import math
import sys


def starts(stream_identifier, calendar_length, block_length, draw_count):
    stream = bytes.fromhex(stream_identifier)
    if len(stream) != 32 or calendar_length < block_length or block_length not in (5, 10):
        raise ValueError("bad registered stream/calendar")
    choices = calendar_length - block_length + 1
    cutoff = ((1 << 64) // choices) * choices
    result = []
    for draw_index in range(draw_count):
        row = []
        for block_index in range(math.ceil(calendar_length / block_length)):
            for attempt_index in range(64):
                message = (stream + draw_index.to_bytes(8, "big") +
                           block_index.to_bytes(4, "big") + attempt_index.to_bytes(4, "big"))
                candidate = int.from_bytes(hashlib.sha256(message).digest()[:8], "big")
                if candidate < cutoff:
                    row.append(1 + candidate % choices)
                    break
            else:
                raise RuntimeError("rejection attempt cap exceeded")
        result.append(row)
    return result


def sequences(start_rows, calendar_length, block_length):
    output = []
    for row in start_rows:
        expanded = []
        for first in row:
            expanded.extend(range(first - 1, first - 1 + block_length))
        output.append(expanded[:calendar_length])
    return output


def adversarial_start(candidates, calendar_length, block_length):
    """Reference rejection path from SM-5 for a supplied digest prefix vector."""
    choices = calendar_length - block_length + 1
    limit = ((1 << 64) // choices) * choices
    for candidate in candidates[:64]:
        if candidate < limit:
            return 1 + candidate % choices
    raise RuntimeError("reference rejection attempt cap exceeded")


def main():
    request = json.loads(sys.stdin.read())
    block_starts = starts(request["stream_id"], request["n"], request["block"], request["draws"])
    answer = {"starts": block_starts,
              "indices": sequences(block_starts, request["n"], request["block"])}
    if "adversarial_candidates" in request:
        answer["adversarial_start"] = adversarial_start(
            request["adversarial_candidates"], request["n"], request["block"])
    sys.stdout.write(json.dumps(answer, separators=(",", ":")))


if __name__ == "__main__":
    main()
