"""Unit tests for the standard Forge 2 HansForgeRobotDriver (offline fake driver)."""

from __future__ import annotations

import math
import time
import unittest
from pathlib import Path

from forge_msgs import JointCommand

from hans_e05_nodes.robot_driver_node import (
    ACTUATOR_ORDER,
    HansForgeRobotDriver,
    OfflineFakeHansDriver,
    load_robot_driver_config,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestHansForgeRobotDriver(unittest.TestCase):
    def test_config_loads_and_defaults_safe(self) -> None:
        cfg = load_robot_driver_config(REPO_ROOT / "config" / "robot.example.yaml", mode_override="fake")
        self.assertEqual(cfg.actuator_order, ACTUATOR_ORDER)
        self.assertFalse(cfg.allow_motion)
        self.assertFalse(cfg.allow_io)

    def test_read_state_and_safe_action_clipping(self) -> None:
        cfg = load_robot_driver_config(REPO_ROOT / "config" / "robot.example.yaml", mode_override="fake")
        # Enable motion/io in-memory for offline fake driver test
        cfg_enabled = type(cfg)(**{**cfg.__dict__, "allow_motion": True, "allow_io": True})
        fake = OfflineFakeHansDriver()
        robot = HansForgeRobotDriver(config=cfg_enabled, driver=fake)
        robot.connect()
        try:
            st = robot.read_joint_state()
            self.assertEqual(tuple(st.name), ACTUATOR_ORDER)
            self.assertEqual(len(st.position), 6)

            # Large requested step should be clamped to max_joint_step_rad (0.15 rad)
            cmd = JointCommand(
                name=list(ACTUATOR_ORDER),
                mode="position",
                position=[1.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            )
            res = robot.send_joint_command(cmd)
            self.assertTrue(res["ok"])
            self.assertAlmostEqual(res["commanded_rad"][0], cfg_enabled.max_joint_step_rad, places=6)

            # End-effector DO allowlist check
            ok_do = robot.set_end_effector("end", 0, True)
            self.assertTrue(ok_do["ok"])
            self.assertEqual(fake.do_history, [("end", 0, 1)])
            bad_do = robot.set_end_effector("end", 9, True)
            self.assertFalse(bad_do["ok"])

            # Emergency stop issues GrpStop and latches motion block
            robot.emergency_stop()
            self.assertEqual(fake.stopped_count, 1)
            blocked = robot.send_joint_command(cmd)
            self.assertFalse(blocked["ok"])
            self.assertEqual(blocked["reason"], "estop_latched")
        finally:
            robot.disconnect()
            self.assertFalse(fake.connected)


if __name__ == "__main__":
    unittest.main()
