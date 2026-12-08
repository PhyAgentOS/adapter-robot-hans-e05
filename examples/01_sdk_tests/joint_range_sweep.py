#!/usr/bin/env python3
"""Safe low-speed per-joint min -> max -> home sweep (dry-run by default; requires --confirm-real)."""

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
    parser.add_argument("--amplitude-deg", type=float, default=5.0, help="Symmetric safe offset (+/- deg, max 10)")
    parser.add_argument("--vel", type=float, default=5.0)
    parser.add_argument("--acc", type=float, default=15.0)
    parser.add_argument("--confirm-real", action="store_true")
    args = parser.parse_args()

    amp = min(abs(args.amplitude_deg), 10.0)
    vel = min(max(args.vel, 1.0), 15.0)
    acc = min(max(args.acc, 5.0), 30.0)

    robot = HansE05Robot(ip=args.ip, port=args.port)
    robot.connect()
    try:
        home = list(robot.read_act_pos()["joints_deg"])
        steps = []
        for idx in range(6):
            q_min = list(home)
            q_min[idx] -= amp
            q_max = list(home)
            q_max[idx] += amp
            steps.extend([
                (idx + 1, "min", q_min),
                (idx + 1, "max", q_max),
                (idx + 1, "home", list(home)),
            ])
        if not args.confirm_real:
            print(json.dumps({"mode": "dry_run", "home_deg": home, "planned_steps": len(steps), "amp_deg": amp}))
            return 0
        for joint_idx, phase, target in steps:
            t0 = time.monotonic()
            robot.move_j(target, vel=vel, acc=acc, wait=True)
            pos = robot.read_act_pos()
            print(
                json.dumps(
                    {
                        "joint": joint_idx,
                        "phase": phase,
                        "elapsed_s": round(time.monotonic() - t0, 3),
                        "achieved_deg": pos["joints_deg"],
                    }
                )
            )
    finally:
        robot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
