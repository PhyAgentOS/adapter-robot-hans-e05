#!/usr/bin/env python3
"""Dora 1.x camera topic smoke test (emits or validates RGB Arrow frames)."""

from __future__ import annotations

import json
import numpy as np
import pyarrow as pa
from dora import Node


def main() -> int:
    node = Node()
    frames = 0
    for event in node:
        if event["type"] in {"STOP", "ERROR", "CLOSE"}:
            break
        if event["type"] != "INPUT":
            continue
        if event["id"] == "tick" and frames < 3:
            frames += 1
            # Synthetic 64x64 RGB test frame verifying Arrow transport
            img = np.zeros((64, 64, 3), dtype=np.uint8)
            node.send_output("image", pa.array(img.ravel()), metadata={"width": 64, "height": 64, "encoding": "rgb8"})
            print(json.dumps({"event": "camera_topic_frame", "frame": frames, "shape": [64, 64, 3]}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
