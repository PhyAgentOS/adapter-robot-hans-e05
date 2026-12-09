"""Offline unit tests for HansE05Service and DoraToolEndpointBinding (no real arm motion)."""

from __future__ import annotations

import asyncio
import math
import threading
import time
import unittest
from pathlib import Path
from typing import Any, Sequence

from forge_msgs import ToolMessage
from forge_tool import TOOL_ENDPOINT_PROTOCOL
from forge_tool.dora import tool_envelope_to_message, tool_message_to_envelope
from forge_tool.wire import ToolEnvelope

from hans_e05_nodes.config import load_config
from hans_e05_nodes.driver import MotionCancelledError
from hans_e05_nodes.service import HansE05Service
from hans_e05_nodes.tools import create_arm_binding


class FakeHansDriver:
    def __init__(self, *, slow_s: float = 0.05) -> None:
        self.slow_s = slow_s
        self.joints_deg = [112.0, 2.7, 92.9, -162.3, -80.4, 319.8]
        self.tcp_mm_deg = [-244.9, 443.2, 499.8, -172.0, -18.3, 150.0]
        self.state = {
            "moving": 0,
            "enabled": 1,
            "error": 0,
            "error_code": 0,
            "estop": 0,
            "safety_guard": 0,
            "electrified": 1,
            "in_pos": 1,
        }
        self.do_log: list[tuple[str, int, int]] = []
        self.stop_calls = 0

    def connect(self) -> "FakeHansDriver":
        return self

    def close(self) -> None:
        pass

    def read_model(self) -> str:
        return "E05-L_Pro"

    def read_fsm(self) -> int:
        return 33

    def read_state(self) -> dict:
        return dict(self.state)

    def read_act_pos(self) -> dict:
        return {
            "joints_deg": list(self.joints_deg),
            "joints_rad": [math.radians(a) for a in self.joints_deg],
            "tcp_mm_deg": list(self.tcp_mm_deg),
        }

    def grp_stop(self) -> None:
        self.stop_calls += 1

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
        cancel_event: threading.Event | None = None,
    ) -> None:
        if cancel_event is not None and cancel_event.wait(self.slow_s):
            self.grp_stop()
            raise MotionCancelledError("cancelled in fake driver")
        elif cancel_event is None:
            time.sleep(self.slow_s)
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
        cancel_event: threading.Event | None = None,
    ) -> None:
        if cancel_event is not None and cancel_event.wait(self.slow_s):
            self.grp_stop()
            raise MotionCancelledError("cancelled in fake driver")
        elif cancel_event is None:
            time.sleep(self.slow_s)
        self.tcp_mm_deg = [float(v) for v in pose_mm_deg]

    def set_end_do(self, bit: int, val: int) -> None:
        self.do_log.append(("end", bit, val))

    def set_box_do(self, bit: int, val: int) -> None:
        self.do_log.append(("box", bit, val))


def _make_invoke(
    endpoint_id: str,
    instance_id: str,
    operation: str,
    tool_id: str,
    invocation_id: str,
    arguments: dict[str, Any],
) -> Any:
    env = ToolEnvelope(
        protocol=TOOL_ENDPOINT_PROTOCOL,
        message_type="tool.invoke.request",
        request_id=f"req-{invocation_id}",
        invocation_id=invocation_id,
        attempt_id="att-1",
        endpoint_id=endpoint_id,
        endpoint_instance_id=instance_id,
        operation=operation,
        payload={
            "arguments": arguments,
            "context": {
                "tool_id": tool_id,
                "implementation_id": "robot.hans_e05",
                "caller_id": "test",
                "metadata": {},
            },
        },
    )
    return tool_envelope_to_message(env).to_arrow()


def _make_lookup(
    msg_type: str,
    endpoint_id: str,
    instance_id: str,
    operation: str,
    invocation_id: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    env = ToolEnvelope(
        protocol=TOOL_ENDPOINT_PROTOCOL,
        message_type=msg_type,
        request_id=f"req-{msg_type}-{invocation_id}",
        invocation_id=invocation_id,
        attempt_id="att-1",
        endpoint_id=endpoint_id,
        endpoint_instance_id=instance_id,
        operation=operation,
        payload=payload or {},
    )
    return tool_envelope_to_message(env).to_arrow()


def run_all_tests() -> None:
    cfg_path = (
        Path(__file__).resolve().parents[1]
        / "skill-template"
        / "profiles"
        / "hans_e05_real"
        / "hans_e05.yaml"
    )
    config = load_config(cfg_path)
    driver = FakeHansDriver(slow_s=0.05)
    service = HansE05Service(config, driver)

    sent_batches: list[Any] = []

    async def sink(batch: Any) -> None:
        sent_batches.append(batch)

    binding = create_arm_binding(
        service,
        endpoint_id=config.endpoint_id,
        endpoint_instance_id="inst-test-1",
        event_sink=sink,
    )

    async def scenario() -> None:
        # 1. Query: robot.read_state
        q_batch = _make_invoke(
            config.endpoint_id, "inst-test-1", "read_state", "robot.read_state", "inv-1", {}
        )
        resp_batches = await binding.dispatch_input(q_batch)
        assert len(resp_batches) == 1
        resp = tool_message_to_envelope(ToolMessage.from_arrow(resp_batches[0]))
        assert resp.message_type == "tool.invoke.response"
        assert resp.payload["outcome"] == "completed"
        assert resp.payload["result"]["status"] == "succeeded"
        assert resp.payload["result"]["outputs"]["model"] == "E05-L_Pro"
        assert resp.payload["result"]["outputs"]["ready_for_motion"] is True

        # 2. Action: motion.move_joints (happy path)
        sent_batches.clear()
        mj_batch = _make_invoke(
            config.endpoint_id,
            "inst-test-1",
            "move_joints",
            "motion.move_joints",
            "inv-2",
            {"joints_deg": [110.0, 5.0, 90.0, -160.0, -80.0, 315.0], "vel_percent": 15.0},
        )
        assert await binding.dispatch_input(mj_batch) == ()
        assert len(sent_batches) == 1
        inv_resp = tool_message_to_envelope(ToolMessage.from_arrow(sent_batches[0]))
        assert inv_resp.payload["outcome"] == "accepted"

        deadline = time.monotonic() + 2.0
        events = []
        while time.monotonic() < deadline:
            events = service.drain_pending_events()
            if events:
                break
            await asyncio.sleep(0.02)
        assert len(events) == 1
        await events[0][0].emit(events[0][1])

        res_batches = await binding.dispatch_input(
            _make_lookup("tool.result.request", config.endpoint_id, "inst-test-1", "move_joints", "inv-2")
        )
        res_env = tool_message_to_envelope(ToolMessage.from_arrow(res_batches[0]))
        assert res_env.payload["status"] == "available"
        assert res_env.payload["result"]["status"] == "succeeded"
        assert res_env.payload["result"]["outputs"]["max_joint_error_deg"] == 0.0

        # 3. Safety rejection: workspace out of bounds
        sent_batches.clear()
        bad_pose = _make_invoke(
            config.endpoint_id,
            "inst-test-1",
            "move_pose",
            "motion.move_pose",
            "inv-3",
            {"pose_mm_deg": [0.0, 0.0, -20.0, 180.0, 0.0, 0.0]},
        )
        assert await binding.dispatch_input(bad_pose) == ()
        rej_env = tool_message_to_envelope(ToolMessage.from_arrow(sent_batches[0]))
        assert rej_env.payload["outcome"] == "rejected"
        assert rej_env.payload["error"]["code"] == "HANS_WORKSPACE_LIMIT_EXCEEDED"

        # 4. Action: motion.move_pose + cancel -> GrpStop
        driver.slow_s = 0.5
        sent_batches.clear()
        mp_batch = _make_invoke(
            config.endpoint_id,
            "inst-test-1",
            "move_pose",
            "motion.move_pose",
            "inv-4",
            {"pose_mm_deg": [-240.0, 440.0, 520.0, -172.0, -18.3, 150.0]},
        )
        assert await binding.dispatch_input(mp_batch) == ()
        ctrl_batches = await binding.dispatch_input(
            _make_lookup(
                "tool.control.request",
                config.endpoint_id,
                "inst-test-1",
                "move_pose",
                "inv-4",
                {"command": "cancel", "reason": "user_stop"},
            )
        )
        ctrl_env = tool_message_to_envelope(ToolMessage.from_arrow(ctrl_batches[0]))
        assert ctrl_env.payload["response"]["status"] == "accepted"

        deadline = time.monotonic() + 2.0
        events = []
        while time.monotonic() < deadline:
            events = service.drain_pending_events()
            if events:
                break
            await asyncio.sleep(0.02)
        assert len(events) == 1
        assert events[0][1].type == "cancelled"
        await events[0][0].emit(events[0][1])
        assert driver.stop_calls == 1

        # 5. Action: io.set_do
        sent_batches.clear()
        do_batch = _make_invoke(
            config.endpoint_id,
            "inst-test-1",
            "set_do",
            "io.set_do",
            "inv-5",
            {"target": "end", "bit": 0, "value": True},
        )
        assert await binding.dispatch_input(do_batch) == ()
        deadline = time.monotonic() + 2.0
        events = []
        while time.monotonic() < deadline:
            events = service.drain_pending_events()
            if events:
                break
            await asyncio.sleep(0.02)
        assert len(events) == 1
        await events[0][0].emit(events[0][1])
        assert driver.do_log == [("end", 0, 1)]

    asyncio.run(scenario())
    print("ALL HANS E05 PAOS NODE UNIT TESTS PASSED")


class TestHansE05Node(unittest.TestCase):
    def test_tool_endpoint_contract(self) -> None:
        run_all_tests()


if __name__ == "__main__":
    run_all_tests()
