#!/usr/bin/env python3
"""Minimal end-effector DO (suction / pneumatic valve) test (dry-run by default)."""

from __future__ import annotations

import argparse
import json
import os
import time

from hans_e05_nodes.driver import HansE05Robot


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ip", default=os.environ.get("HANS_E05_IP", "192.168.10.10"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("HANS_E05_PORT", "10003")))
    parser.add_argument("--target", choices=["end", "box"], default="end")
    parser.add_argument("--bit", type=int, default=0)
    parser.add_argument("--hold-s", type=float, default=0.5)
    parser.add_argument("--confirm-real", action="store_true", help="Actually toggle live controller DO")
    args = parser.parse_args()

    print(
        json.dumps(
            {
                "mode": "real" if args.confirm_real else "dry_run",
                "target": args.target,
                "bit": args.bit,
                "hold_s": args.hold_s,
            }
        )
    )
    if not args.confirm_real:
        print("Dry-run only (no DO actuated). Pass --confirm-real to actuate end/box DO.")
        return 0

    robot = HansE05Robot(ip=args.ip, port=args.port)
    robot.connect()
    try:
        setter = robot.set_end_do if args.target == "end" else robot.set_box_do
        setter(args.bit, 1)
        time.sleep(max(0.1, min(args.hold_s, 3.0)))
        setter(args.bit, 0)
        print(json.dumps({"ok": True, "target": args.target, "bit": args.bit, "cycled": [1, 0]}))
    finally:
        robot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
