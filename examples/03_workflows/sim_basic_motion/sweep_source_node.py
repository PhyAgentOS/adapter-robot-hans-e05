#!/usr/bin/env python3
"""Dora 1.x trajectory source driving all 6 joints through min -> max -> zero."""

from __future__ import annotations

import json
import time

from dora import Node
from forge_msgs import JointCommand, JointState

ACTUATOR_ORDER = ["joint1", "joint2", "joint3", "joint4", "joint5", "joint6"]
JOINT_MIN_RAD = [-3.14, -2.35, -2.61, -3.14, -2.56, -3.14]
JOINT_MAX_RAD = [3.14, 2.35, 2.61, 3.14, 2.56, 3.14]


def main() -> int:
    node = Node()
    waypoints: list[tuple[str, list[float]]] = []
    for idx in range(6):
        q_min = [0.0] * 6
        q_min[idx] = JOINT_MIN_RAD[idx] * 0.5
        q_max = [0.0] * 6
        q_max[idx] = JOINT_MAX_RAD[idx] * 0.5
        waypoints.extend([
            (f"joint{idx + 1}_min", q_min),
            (f"joint{idx + 1}_max", q_max),
            (f"joint{idx + 1}_zero", [0.0] * 6),
        ])

    wp_idx = 0
    states = 0
    for event in node:
        if event["type"] in {"STOP", "ERROR", "CLOSE"}:
            break
        if event["type"] != "INPUT":
            continue
        if event["id"] == "tick":
            label, q = waypoints[wp_idx % len(waypoints)]
            cmd = JointCommand(name=ACTUATOR_ORDER, mode="position", position=q)
            node.send_output("joint_command", cmd.to_arrow())
            if wp_idx < len(waypoints):
                print(json.dumps({"event": "sim_waypoint", "index": wp_idx + 1, "label": label}), flush=True)
            wp_idx += 1
        elif event["id"] == "joint_state":
            state = JointState.from_arrow(event["value"])
            states += 1
            if states in (1, 20, 60, 100):
                print(
                    json.dumps(
                        {
                            "event": "sim_state",
                            "count": states,
                            "qpos_rad": [round(float(x), 3) for x in state.position],
                        }
                    ),
                    flush=True,
                )
    print(json.dumps({"summary": "sim_sweep_source_done", "waypoints_sent": wp_idx, "states_seen": states}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
