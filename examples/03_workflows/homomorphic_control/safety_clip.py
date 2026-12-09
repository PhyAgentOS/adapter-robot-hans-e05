#!/usr/bin/env python3
"""Dora 1.x safety clipper for homomorphic control (clamps joint limits & max per-step delta)."""

from __future__ import annotations

import argparse
import math
import time

from dora import Node
from forge_msgs import JointCommand, JointState

ACTUATOR_ORDER = ["joint1", "joint2", "joint3", "joint4", "joint5", "joint6"]
JOINT_MIN_RAD = [-3.14, -2.35, -2.61, -3.14, -2.56, -3.14]
JOINT_MAX_RAD = [3.14, 2.35, 2.61, 3.14, 2.56, 3.14]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-step-rad", type=float, default=0.10)
    args = parser.parse_args()

    node = Node()
    last_q = [0.0] * 6

    for event in node:
        if event["type"] in {"STOP", "ERROR", "CLOSE"}:
            break
        if event["type"] != "INPUT":
            continue
        if event["id"] == "follower_state":
            st = JointState.from_arrow(event["value"])
            if len(st.position) == 6:
                last_q = [float(x) for x in st.position]
        elif event["id"] == "master_command":
            cmd = JointCommand.from_arrow(event["value"])
            if not cmd.position or len(cmd.position) != 6:
                continue
            clipped: list[float] = []
            for i, raw in enumerate(cmd.position):
                v = max(JOINT_MIN_RAD[i], min(JOINT_MAX_RAD[i], float(raw)))
                diff = v - last_q[i]
                if abs(diff) > args.max_step_rad:
                    v = last_q[i] + math.copysign(args.max_step_rad, diff)
                clipped.append(v)
            out = JointCommand(name=ACTUATOR_ORDER, mode="position", position=clipped)
            node.send_output("safe_command", out.to_arrow())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
