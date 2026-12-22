"""Sandbox entrypoint for the Wantisari Momentum race entry.

The grader runs this file in a network-isolated container. Its only job is
to copy the bind-by-receipt file that sits beside it (``/bot/PREDICTED.json``
in the sandbox) into the output directory, byte for byte, so the house can
verify the predicted.gg agent bound to this entry and read that agent's
signed race-window snapshot. Nothing else written here is scored.
"""

import json
import os
import sys

# The bind file gate caps PREDICTED.json at 16,384 bytes; fail loudly in
# the sandbox log instead of shipping a document the scorer will reject.
MAX_BIND_BYTES = 16384


def candidate_sources():
    """Yield the places PREDICTED.json may live, best first."""
    here = os.path.dirname(os.path.abspath(__file__))
    yield os.path.join(here, "PREDICTED.json")
    yield "/bot/PREDICTED.json"
    yield os.path.join(os.getcwd(), "PREDICTED.json")


def find_bind_file():
    for path in candidate_sources():
        if os.path.isfile(path):
            return path
    return None


def main():
    source = find_bind_file()
    if source is None:
        print("PREDICTED.json not found beside main.py", file=sys.stderr)
        return 1
    output_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    destination = os.path.join(output_dir, "PREDICTED.json")
    # Copy raw bytes: the receipt signature covers the order payload, and a
    # re-serialised JSON document would not be byte-identical across runs.
    with open(source, "rb") as handle:
        payload = handle.read()
    if not payload.strip():
        print("PREDICTED.json is empty", file=sys.stderr)
        return 1
    if len(payload) > MAX_BIND_BYTES:
        print(f"PREDICTED.json is {len(payload)} bytes, over the cap", file=sys.stderr)
        return 1
    try:
        document = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        print(f"PREDICTED.json is not valid UTF-8 JSON: {error}", file=sys.stderr)
        return 1
    receipt = document.get("receipt") or {}
    if not document.get("handle") or not receipt.get("signature"):
        print("PREDICTED.json lacks a handle or signed receipt", file=sys.stderr)
        return 1
    with open(destination, "wb") as handle:
        handle.write(payload)
    print(f"copied {len(payload)} bytes to {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
