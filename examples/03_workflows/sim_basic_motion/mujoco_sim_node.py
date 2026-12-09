#!/usr/bin/env python3
"""Dora 1.x MuJoCo simulation node for Han's Robot E05-L Pro."""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import mujoco
from dora import Node
from forge_msgs import JointCommand, JointState

ACTUATOR_ORDER = ["joint1", "joint2", "joint3", "joint4", "joint5", "joint6"]
DEFAULT_SCENE = Path(__file__).resolve().parents[3] / "assets" / "mjcf" / "scene.xml"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, default=DEFAULT_SCENE)
    parser.add_argument("--substeps", type=int, default=25, help="MuJoCo steps per Dora tick (25*2ms=50ms)")
    args = parser.parse_args()

    model = mujoco.MjModel.from_xml_path(str(args.scene))
    data = mujoco.MjData(model)
    assert model.nq == 6 and model.nu == 6

    node = Node()
    steps = 0
    cmds = 0

    for event in node:
        etype = event["type"]
        if etype in {"STOP", "ERROR", "CLOSE"}:
            break
        if etype != "INPUT":
            continue
        eid = event["id"]
        if eid == "joint_command":
            cmd = JointCommand.from_arrow(event["value"])
            if cmd.position and len(cmd.position) == 6:
                for i in range(6):
                    lo, hi = float(model.actuator_ctrlrange[i, 0]), float(model.actuator_ctrlrange[i, 1])
                    data.ctrl[i] = max(lo, min(hi, float(cmd.position[i])))
                cmds += 1
        elif eid == "tick":
            for _ in range(args.substeps):
                mujoco.mj_step(model, data)
            steps += args.substeps
            qpos = [float(x) for x in data.qpos[:6]]
            qvel = [float(x) for x in data.qvel[:6]]
            if not all(math.isfinite(x) for x in qpos + qvel):
                raise RuntimeError("NaN/Inf detected in MuJoCo simulation state")
            state = JointState(
                name=ACTUATOR_ORDER,
                position=qpos,
                velocity=qvel,
                effort=[0.0] * 6,
            )
            node.send_output("joint_state", state.to_arrow())

    print(
        json.dumps(
            {
                "summary": "mujoco_sim_node_done",
                "total_physics_steps": steps,
                "commands_applied": cmds,
                "final_qpos_rad": [round(float(x), 4) for x in data.qpos[:6]],
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
