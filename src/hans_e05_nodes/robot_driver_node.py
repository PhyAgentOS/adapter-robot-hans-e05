"""Standard Forge 2 Robot Driver Dora node (JointState / JointCommand in radians).

Implements the Robot Onboarding Handbook (§8) unified robot driver interface
alongside the Gateway ToolEndpoint node (`hans_e05_nodes.main`):
- connect / disconnect
- read_state -> `forge_msgs.JointState` (radians, `joint1..joint6`)
- send_action <- `forge_msgs.JointCommand` (radians) with limit clipping & step checks
- emergency stop (`emergency_stop` input -> HRIF `GrpStop`)
- end-effector digital output (`end_effector_cmd` input -> `SetEndDO` / `SetBoxDO`)
- supports `--mode fake` (offline CI/simulation) and `--mode real` (HRIF TCP 10003)
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import pyarrow as pa
import yaml
from dora import Node
from forge_msgs import JointCommand, JointState

from .driver import HansDriverProtocol, HansE05Robot

logger = logging.getLogger(__name__)

ACTUATOR_ORDER: tuple[str, ...] = (
    "joint1",
    "joint2",
    "joint3",
    "joint4",
    "joint5",
    "joint6",
)
DEFAULT_MIN_RAD: tuple[float, ...] = (-3.14, -2.35, -2.61, -3.14, -2.56, -3.14)
DEFAULT_MAX_RAD: tuple[float, ...] = (3.14, 2.35, 2.61, 3.14, 2.56, 3.14)


@dataclass(frozen=True)
class RobotDriverConfig:
    ip: str = "192.168.10.10"
    port: int = 10003
    rbt_id: int = 0
    socket_timeout_s: float = 3.0
    mode: str = "fake"
    allow_motion: bool = False
    allow_io: bool = False
    actuator_order: tuple[str, ...] = ACTUATOR_ORDER
    joint_min_rad: tuple[float, ...] = DEFAULT_MIN_RAD
    joint_max_rad: tuple[float, ...] = DEFAULT_MAX_RAD
    max_joint_step_rad: float = 0.15
    joint_vel_percent: float = 10.0
    joint_acc_percent: float = 20.0
    allowed_end_do_bits: tuple[int, ...] = (0, 1, 2, 3)
    allowed_box_do_bits: tuple[int, ...] = (0, 1, 2, 3, 4, 5, 6, 7)


def load_robot_driver_config(path: Path | None = None, *, mode_override: str | None = None) -> RobotDriverConfig:
    raw: dict[str, Any] = {}
    if path is not None and path.is_file():
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    robot = raw.get("robot") or {}
    kin = raw.get("kinematics") or {}
    ee = raw.get("end_effector") or {}
    safety = raw.get("safety") or {}

    ip = os.environ.get("HANS_E05_IP", str(robot.get("ip", "192.168.10.10")))
    port = int(os.environ.get("HANS_E05_PORT", robot.get("port", 10003)))
    mode = mode_override or os.environ.get("HANS_E05_MODE", str(robot.get("mode", "fake")))
    order = tuple(kin.get("actuator_order", ACTUATOR_ORDER))
    if len(order) != 6:
        raise ValueError(f"actuator_order must have 6 joints, got {len(order)}")
    jmin = tuple(float(v) for v in kin.get("joint_min_rad", DEFAULT_MIN_RAD))
    jmax = tuple(float(v) for v in kin.get("joint_max_rad", DEFAULT_MAX_RAD))
    if len(jmin) != 6 or len(jmax) != 6:
        raise ValueError("joint_min_rad and joint_max_rad must each have 6 entries")

    return RobotDriverConfig(
        ip=ip,
        port=port,
        rbt_id=int(robot.get("rbt_id", 0)),
        socket_timeout_s=float(robot.get("socket_timeout_s", 3.0)),
        mode=mode,
        allow_motion=bool(safety.get("allow_motion", False)),
        allow_io=bool(safety.get("allow_io", False)),
        actuator_order=order,
        joint_min_rad=jmin,
        joint_max_rad=jmax,
        max_joint_step_rad=float(safety.get("max_joint_step_rad", 0.15)),
        joint_vel_percent=float(safety.get("default_joint_vel_percent", 10.0)),
        joint_acc_percent=float(safety.get("default_joint_acc_percent", 20.0)),
        allowed_end_do_bits=tuple(int(b) for b in ee.get("allowed_end_do_bits", (0, 1, 2, 3))),
        allowed_box_do_bits=tuple(int(b) for b in ee.get("allowed_box_do_bits", (0, 1, 2, 3, 4, 5, 6, 7))),
    )


class OfflineFakeHansDriver:
    """Deterministic in-memory driver for offline Forge Robot Driver tests."""

    def __init__(self, initial_rad: Sequence[float] = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)) -> None:
        self.joints_deg: list[float] = [math.degrees(float(v)) for v in initial_rad]
        self.tcp_mm_deg: list[float] = [0.0, 0.0, 1326.5, 0.0, 0.0, 0.0]
        self.connected: bool = False
        self.stopped_count: int = 0
        self.do_history: list[tuple[str, int, int]] = []

    def connect(self) -> "OfflineFakeHansDriver":
        self.connected = True
        return self

    def close(self) -> None:
        self.connected = False

    def read_model(self) -> str:
        return "E05-L_Pro (fake)"

    def read_fsm(self) -> int:
        return 33

    def read_state(self) -> dict[str, int]:
        return {
            "moving": 0,
            "enabled": 1,
            "error": 0,
            "error_code": 0,
            "estop": 0,
            "safety_guard": 0,
            "electrified": 1,
            "in_pos": 1,
        }

    def read_act_pos(self) -> dict[str, list[float]]:
        return {
            "joints_deg": list(self.joints_deg),
            "joints_rad": [math.radians(v) for v in self.joints_deg],
            "tcp_mm_deg": list(self.tcp_mm_deg),
        }

    def grp_stop(self) -> None:
        self.stopped_count += 1

    def move_j(
        self,
        joints_deg: Sequence[float],
        *,
        vel: float,
        acc: float,
        radius: float = 0.0,
        wait: bool = True,
        timeout_s: float = 45.0,
        poll_s: float = 0.08,
        cancel_event: Any = None,
    ) -> None:
        self.joints_deg = [float(v) for v in joints_deg]

    def move_l(
        self,
        pose_mm_deg: Sequence[float],
        *,
        vel: float,
        acc: float,
        radius: float = 0.0,
        wait: bool = True,
        timeout_s: float = 45.0,
        poll_s: float = 0.08,
        cancel_event: Any = None,
    ) -> None:
        self.tcp_mm_deg = [float(v) for v in pose_mm_deg]

    def set_end_do(self, bit: int, val: int) -> None:
        self.do_history.append(("end", bit, val))

    def set_box_do(self, bit: int, val: int) -> None:
        self.do_history.append(("box", bit, val))


@dataclass
class HansForgeRobotDriver:
    """Unified Forge 2 robot driver with radian JointState/JointCommand conversion and safety guards."""

    config: RobotDriverConfig
    driver: HansDriverProtocol
    _last_positions_rad: list[float] = field(default_factory=lambda: [0.0] * 6)
    _estop_latched: bool = False

    def connect(self) -> None:
        self.driver.connect()
        pos = self.driver.read_act_pos()
        self._last_positions_rad = [float(v) for v in pos["joints_rad"]]
        logger.info(
            "[hans_robot_driver] connected mode=%s ip=%s:%s allow_motion=%s allow_io=%s",
            self.config.mode,
            self.config.ip,
            self.config.port,
            self.config.allow_motion,
            self.config.allow_io,
        )

    def disconnect(self) -> None:
        self.driver.close()
        logger.info("[hans_robot_driver] disconnected")

    def read_joint_state(self) -> JointState:
        pos = self.driver.read_act_pos()
        q_rad = [float(v) for v in pos["joints_rad"]]
        self._last_positions_rad = q_rad
        return JointState(
            name=list(self.config.actuator_order),
            position=q_rad,
            velocity=[0.0] * 6,
            effort=[0.0] * 6,
        )

    def clip_and_validate_action(self, target_rad: Sequence[float]) -> list[float]:
        if len(target_rad) != 6:
            raise ValueError(f"Expected 6 joint targets (rad), got {len(target_rad)}")
        clipped: list[float] = []
        for idx, raw in enumerate(target_rad):
            val = float(raw)
            if not math.isfinite(val):
                raise ValueError(f"Non-finite joint target at index {idx}: {raw}")
            lo, hi = self.config.joint_min_rad[idx], self.config.joint_max_rad[idx]
            val = max(lo, min(hi, val))
            cur = self._last_positions_rad[idx]
            step = val - cur
            if abs(step) > self.config.max_joint_step_rad:
                val = cur + math.copysign(self.config.max_joint_step_rad, step)
            clipped.append(val)
        return clipped

    def send_joint_command(self, cmd: JointCommand) -> dict[str, Any]:
        if self._estop_latched:
            return {"ok": False, "reason": "estop_latched"}
        if not self.config.allow_motion:
            logger.warning("[hans_robot_driver] motion blocked: safety.allow_motion=false")
            return {"ok": False, "reason": "motion_disabled_in_config"}
        if not cmd.position:
            return {"ok": False, "reason": "missing_position"}

        # Reorder command positions into canonical actuator_order if names are supplied
        if cmd.name:
            name_to_pos = dict(zip(cmd.name, cmd.position))
            ordered = [
                float(name_to_pos.get(name, self._last_positions_rad[i]))
                for i, name in enumerate(self.config.actuator_order)
            ]
        else:
            ordered = [float(v) for v in cmd.position]

        safe_rad = self.clip_and_validate_action(ordered)
        safe_deg = [math.degrees(v) for v in safe_rad]
        self.driver.move_j(
            safe_deg,
            vel=self.config.joint_vel_percent,
            acc=self.config.joint_acc_percent,
            wait=True,
        )
        self._last_positions_rad = safe_rad
        return {"ok": True, "commanded_rad": safe_rad}

    def emergency_stop(self) -> None:
        self._estop_latched = True
        try:
            self.driver.grp_stop()
        except Exception as exc:  # noqa: BLE001
            logger.error("[hans_robot_driver] GrpStop failed: %s", exc)
        logger.warning("[hans_robot_driver] emergency stop issued and latched")

    def set_end_effector(self, target: str, bit: int, value: bool) -> dict[str, Any]:
        if not self.config.allow_io:
            return {"ok": False, "reason": "io_disabled_in_config"}
        val_int = 1 if value else 0
        if target == "end":
            if bit not in self.config.allowed_end_do_bits:
                return {"ok": False, "reason": f"end_do_bit_not_allowed:{bit}"}
            self.driver.set_end_do(bit, val_int)
        elif target == "box":
            if bit not in self.config.allowed_box_do_bits:
                return {"ok": False, "reason": f"box_do_bit_not_allowed:{bit}"}
            self.driver.set_box_do(bit, val_int)
        else:
            return {"ok": False, "reason": f"invalid_target:{target}"}
        return {"ok": True, "target": target, "bit": bit, "value": value}


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Han's E05-L Pro standard Forge 2 Robot Driver Dora node")
    parser.add_argument("--config", type=Path, default=None, help="Path to config/robot.example.yaml")
    parser.add_argument("--mode", choices=["fake", "real"], default=None, help="Override driver mode")
    args = parser.parse_args(argv)

    cfg = load_robot_driver_config(args.config, mode_override=args.mode)
    raw_driver: HansDriverProtocol
    if cfg.mode == "real":
        raw_driver = HansE05Robot(ip=cfg.ip, port=cfg.port, rbt_id=cfg.rbt_id, timeout=cfg.socket_timeout_s)
    else:
        raw_driver = OfflineFakeHansDriver()

    robot = HansForgeRobotDriver(config=cfg, driver=raw_driver)
    robot.connect()
    node = Node()

    try:
        for event in node:
            etype = event["type"]
            if etype in {"STOP", "ERROR", "CLOSE"}:
                break
            if etype != "INPUT":
                continue
            eid = event["id"]
            try:
                if eid == "tick":
                    state = robot.read_joint_state()
                    node.send_output("joint_state", state.to_arrow())
                elif eid == "joint_command":
                    cmd = JointCommand.from_arrow(event["value"])
                    res = robot.send_joint_command(cmd)
                    node.send_output("driver_status", pa.array([json.dumps(res)]))
                elif eid == "emergency_stop":
                    robot.emergency_stop()
                    node.send_output("driver_status", pa.array([json.dumps({"ok": True, "estop": True})]))
                elif eid == "end_effector_cmd":
                    payload = json.loads(event["value"].to_pylist()[0])
                    res = robot.set_end_effector(
                        str(payload.get("target", "end")),
                        int(payload.get("bit", 0)),
                        bool(payload.get("value", False)),
                    )
                    node.send_output("driver_status", pa.array([json.dumps(res)]))
            except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
                logger.warning("[hans_robot_driver] input %s error: %s", eid, exc)
                node.send_output("driver_status", pa.array([json.dumps({"ok": False, "error": str(exc)})]))
    finally:
        robot.disconnect()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
