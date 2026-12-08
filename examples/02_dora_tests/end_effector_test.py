#!/usr/bin/env python3
"""Dora 1.x end-effector DO topic test (dry-run against fake driver or config guard)."""

from __future__ import annotations

import json
import pyarrow as pa
from dora import Node


def main() -> int:
    node = Node()
    sent = 0
    for event in node:
        if event["type"] in {"STOP", "ERROR", "CLOSE"}:
            break
        if event["type"] != "INPUT":
            continue
        if event["id"] == "tick" and sent < 2:
            val = sent == 0
            sent += 1
            payload = json.dumps({"target": "end", "bit": 0, "value": val})
            node.send_output("end_effector_cmd", pa.array([payload]))
            print(json.dumps({"event": "end_effector_cmd_sent", "bit": 0, "value": val}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
