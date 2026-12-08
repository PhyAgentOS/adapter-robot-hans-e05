#!/usr/bin/env python3
"""Minimal single-joint low-speed MoveJ test (dry-run by default; requires --confirm-real)."""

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
    parser.add_argument("--joint", type=int, default=1, choices=[1, 2, 3, 4, 5, 6])
    parser.add_argument("--delta-deg", type=float, default=1.0)
    parser.add_argument("--vel", type=float, default=5.0, help="MoveJ velocity percent (max 15)")
    parser.add_argument("--acc", type=float, default=15.0, help="MoveJ acceleration percent (max 30)")
    parser.add_argument("--confirm-real", action="store_true", help="Actually dispatch MoveJ to the live arm")
    args = parser.parse_args()

    if abs(args.delta_deg) > 10.0:
        raise SystemExit("Safety cap: |delta-deg| must be <= 10.0 deg for minimal single-joint test")
    vel = min(max(args.vel, 1.0), 15.0)
    acc = min(max(args.acc, 5.0), 30.0)

    robot = HansE05Robot(ip=args.ip, port=args.port)
    robot.connect()
    try:
        st = robot.read_state()
        pos = robot.read_act_pos()
        start_q = list(pos["joints_deg"])
        target_q = list(start_q)
        target_q[args.joint - 1] += args.delta_deg

        plan = {
            "mode": "real" if args.confirm_real else "dry_run",
            "joint": args.joint,
            "start_joints_deg": start_q,
            "target_joints_deg": target_q,
            "vel_percent": vel,
            "acc_percent": acc,
            "controller_state": st,
        }
        print(json.dumps(plan, ensure_ascii=False))
        if not args.confirm_real:
            print("Dry-run only (zero motion). Pass --confirm-real with operator at E-stop to execute.")
            return 0

        if not st.get("enabled") or st.get("error") or st.get("estop") or st.get("safety_guard"):
            raise SystemExit(f"Controller not ready for motion: {st}")

        t0 = time.monotonic()
        robot.move_j(target_q, vel=vel, acc=acc, wait=True)
        mid_pos = robot.read_act_pos()
        robot.move_j(start_q, vel=vel, acc=acc, wait=True)
        end_pos = robot.read_act_pos()
        print(
            json.dumps(
                {
                    "ok": True,
                    "elapsed_s": round(time.monotonic() - t0, 3),
                    "mid_joints_deg": mid_pos["joints_deg"],
                    "returned_joints_deg": end_pos["joints_deg"],
                },
                ensure_ascii=False,
            )
        )
    finally:
        robot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
