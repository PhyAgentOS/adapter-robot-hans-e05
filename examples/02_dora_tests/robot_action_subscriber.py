#!/usr/bin/env python3
"""Dora 1.x test node that consumes JointState and optionally publishes JointCommand."""

from __future__ import annotations

import argparse
import json
import math
import time

from dora import Node
from forge_msgs import JointCommand, JointState

ACTUATOR_ORDER = ["joint1", "joint2", "joint3", "joint4", "joint5", "joint6"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--send-commands", action="store_true", help="Emit small test JointCommand frames")
    args = parser.parse_args()

    node = Node()
    state_count = 0
    cmd_count = 0
    status_count = 0

    for event in node:
        etype = event["type"]
        if etype in {"STOP", "ERROR", "CLOSE"}:
            break
        if etype != "INPUT":
            continue
        eid = event["id"]
        if eid == "joint_state":
            state = JointState.from_arrow(event["value"])
            state_count += 1
            if state_count <= 5 or state_count % 10 == 0:
                print(
                    json.dumps(
                        {
                            "event": "joint_state",
                            "count": state_count,
                            "name": list(state.name),
                            "position_rad": [round(float(x), 4) for x in state.position],
                        }
                    ),
                    flush=True,
                )
        elif eid == "driver_status":
            status_count += 1
            msg = event["value"].to_pylist()[0]
            print(json.dumps({"event": "driver_status", "count": status_count, "status": msg}), flush=True)
        elif eid == "tick" and args.send_commands and cmd_count < 3:
            cmd_count += 1
            delta = 0.02 * cmd_count
            cmd = JointCommand(
                name=ACTUATOR_ORDER,
                mode="position",
                position=[delta, 0.0, 0.0, 0.0, 0.0, 0.0],
            )
            node.send_output("joint_command", cmd.to_arrow())
            print(
                json.dumps({"event": "joint_command_sent", "count": cmd_count, "j1_deg": round(math.degrees(delta), 2)}),
                flush=True,
            )

    print(
        json.dumps(
            {
                "summary": "dora_test_complete",
                "states_received": state_count,
                "commands_sent": cmd_count,
                "statuses_received": status_count,
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
