#!/usr/bin/env python3
"""Minimal controller safety stop (HRIF GrpStop) check (dry-run by default)."""

from __future__ import annotations

import argparse
import json
import os

from hans_e05_nodes.driver import HansE05Robot


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ip", default=os.environ.get("HANS_E05_IP", "192.168.10.10"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("HANS_E05_PORT", "10003")))
    parser.add_argument("--confirm-real", action="store_true", help="Send HRIF GrpStop to live controller")
    args = parser.parse_args()

    robot = HansE05Robot(ip=args.ip, port=args.port)
    robot.connect()
    try:
        before = robot.read_state()
        if not args.confirm_real:
            print(json.dumps({"mode": "dry_run", "state_before": before}))
            return 0
        robot.grp_stop()
        after = robot.read_state()
        print(json.dumps({"mode": "real", "grp_stop": "sent", "state_before": before, "state_after": after}))
    finally:
        robot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
