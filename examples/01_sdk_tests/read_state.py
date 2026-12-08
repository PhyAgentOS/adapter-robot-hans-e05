#!/usr/bin/env python3
"""Minimal HRIF TCP read-only state test (zero physical motion)."""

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
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--interval-s", type=float, default=0.3)
    args = parser.parse_args()

    robot = HansE05Robot(ip=args.ip, port=args.port)
    robot.connect()
    try:
        model = robot.read_model()
        for idx in range(args.samples):
            fsm = robot.read_fsm()
            st = robot.read_state()
            pos = robot.read_act_pos()
            record = {
                "sample": idx + 1,
                "timestamp": time.time(),
                "model": model,
                "fsm": fsm,
                "state": st,
                "joints_deg": pos["joints_deg"],
                "joints_rad": [round(x, 6) for x in pos["joints_rad"]],
                "tcp_mm_deg": pos["tcp_mm_deg"],
            }
            print(json.dumps(record, ensure_ascii=False))
            if idx + 1 < args.samples:
                time.sleep(args.interval_s)
    finally:
        robot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
