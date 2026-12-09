"""Business service for Han's Robot E05-L Pro PAOS ToolEndpoint."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from forge_tool import (
    ToolAccepted,
    ToolControlResponse,
    ToolEndpointError,
    ToolError,
    ToolEvent,
    ToolEventEmitter,
    ToolExecutionKey,
    ToolExecutionStatus,
    ToolResult,
    ToolResultResponse,
)

from .config import HansNodeConfig
from .driver import HansDriverProtocol, MotionCancelledError, MotionUncertainError

TERMINAL_PHASES = frozenset(("completed", "failed", "cancelled", "unknown"))
MAX_RETAINED_RECORDS = 128


class ServiceError(RuntimeError):
    """Business-level failure returned as a terminal failed ToolResult."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.error = ToolError(
            code=code,
            message=message,
            retryable=retryable,
            details=dict(details or {}),
        )


@dataclass
class ActionRecord:
    key: ToolExecutionKey
    operation: str
    started_at: float
    emitter: ToolEventEmitter
    phase: str = "running"
    outputs: dict[str, Any] = field(default_factory=dict)
    error: ToolError | None = None
    finished_at: float | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    terminal_event_queued: bool = False


class HansE05Service:
    """Thread-safe service coordinating read_state, motion actions, and DO IO."""

    def __init__(
        self,
        config: HansNodeConfig,
        driver: HansDriverProtocol,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config = config
        self._driver = driver
        self._clock = clock
        self._lock = threading.Lock()
        self._records: dict[ToolExecutionKey, ActionRecord] = {}
        self._record_order: list[ToolExecutionKey] = []
        self._active_key: ToolExecutionKey | None = None
        self._pending_events: deque[tuple[ToolEventEmitter, ToolEvent]] = deque()
        self._model_cache: str | None = None

    @property
    def config(self) -> HansNodeConfig:
        return self._config

    # ── Read-only Query ────────────────────────────────────────────────

    def read_state(self) -> dict[str, Any]:
        try:
            if self._model_cache is None:
                self._model_cache = self._driver.read_model()
            fsm = self._driver.read_fsm()
            st = self._driver.read_state()
            pos = self._driver.read_act_pos()
        except Exception as exc:  # noqa: BLE001
            raise ServiceError(
                "HANS_COMMUNICATION_ERROR",
                f"failed to read state from Han's controller {self._config.robot.ip}:{self._config.robot.port}: {exc}",
                retryable=True,
            ) from exc

        moving = bool(st.get("moving", 0))
        enabled = bool(st.get("enabled", 0))
        error = bool(st.get("error", 0))
        error_code = int(st.get("error_code", 0))
        estop = bool(st.get("estop", 0))
        safety_guard = bool(st.get("safety_guard", 0))
        electrified = bool(st.get("electrified", 0))
        in_pos = bool(st.get("in_pos", 0))
        ready_for_motion = (
            enabled and not error and not estop and not safety_guard and not moving
        )

        joints_deg = [round(float(v), 4) for v in pos["joints_deg"]]
        joints_rad = [round(float(v), 6) for v in pos["joints_rad"]]
        tcp_mm_deg = [round(float(v), 4) for v in pos["tcp_mm_deg"]]

        return {
            "model": str(self._model_cache),
            "fsm": int(fsm),
            "ready_for_motion": ready_for_motion,
            "moving": moving,
            "enabled": enabled,
            "error": error,
            "error_code": error_code,
            "estop": estop,
            "safety_guard": safety_guard,
            "electrified": electrified,
            "in_pos": in_pos,
            "joints_deg": joints_deg,
            "joints_rad": joints_rad,
            "tcp_mm_deg": tcp_mm_deg,
            "tcp_pose_m_deg": {
                "x_m": round(tcp_mm_deg[0] / 1000.0, 6),
                "y_m": round(tcp_mm_deg[1] / 1000.0, 6),
                "z_m": round(tcp_mm_deg[2] / 1000.0, 6),
                "rx_deg": tcp_mm_deg[3],
                "ry_deg": tcp_mm_deg[4],
                "rz_deg": tcp_mm_deg[5],
            },
            "motion_enabled_in_config": self._config.safety.allow_motion,
            "io_enabled_in_config": self._config.safety.allow_io,
        }

    # ── Preflight & Action Admission ───────────────────────────────────

    def _preflight_motion(self) -> dict[str, Any]:
        if not self._config.safety.allow_motion:
            raise ToolEndpointError(
                ToolError(
                    code="HANS_MOTION_DISABLED",
                    message="motion is disabled by hans_e05.yaml (safety.allow_motion=false)",
                    retryable=False,
                )
            )
        try:
            st = self._driver.read_state()
        except Exception as exc:  # noqa: BLE001
            raise ToolEndpointError(
                ToolError(
                    code="HANS_COMMUNICATION_ERROR",
                    message=f"cannot verify robot state before motion: {exc}",
                    retryable=True,
                )
            ) from exc

        if st.get("estop", 0):
            raise ToolEndpointError(
                ToolError(code="HANS_ESTOP_ACTIVE", message="robot emergency stop is active", retryable=False)
            )
        if st.get("safety_guard", 0):
            raise ToolEndpointError(
                ToolError(code="HANS_SAFETY_GUARD", message="robot safety guard is triggered", retryable=False)
            )
        if st.get("error", 0):
            raise ToolEndpointError(
                ToolError(
                    code="HANS_ROBOT_ERROR",
                    message=f"robot is in error state (error_code={st.get('error_code', 0)})",
                    retryable=False,
                    details={"error_code": int(st.get("error_code", 0))},
                )
            )
        if not st.get("enabled", 0):
            raise ToolEndpointError(
                ToolError(
                    code="HANS_NOT_ENABLED",
                    message="robot servos are not enabled; enable the arm before issuing motion",
                    retryable=False,
                )
            )
        if st.get("moving", 0):
            raise ToolEndpointError(
                ToolError(
                    code="HANS_BUSY",
                    message="robot controller reports active motion",
                    retryable=True,
                )
            )
        return st

    def _reserve_action(
        self,
        key: ToolExecutionKey,
        operation: str,
        emitter: ToolEventEmitter,
    ) -> tuple[ActionRecord, bool]:
        with self._lock:
            existing = self._records.get(key)
            if existing is not None:
                return existing, False
            if self._active_key is not None:
                active = self._records.get(self._active_key)
                if active is not None and active.phase not in TERMINAL_PHASES:
                    raise ToolEndpointError(
                        ToolError(
                            code="HANS_BUSY",
                            message=f"robot hardware is busy executing {active.operation}",
                            retryable=True,
                            details={"active_operation": active.operation},
                        )
                    )
                self._active_key = None

            record = ActionRecord(
                key=key,
                operation=operation,
                started_at=self._clock(),
                emitter=emitter,
                phase="running",
            )
            self._records[key] = record
            self._record_order.append(key)
            self._active_key = key
            self._prune_locked()
            return record, True

    def _prune_locked(self) -> None:
        done = [
            k
            for k in self._record_order
            if k in self._records and self._records[k].phase in TERMINAL_PHASES
        ]
        for old in done[:-MAX_RETAINED_RECORDS]:
            self._record_order.remove(old)
            self._records.pop(old, None)

    def _finish_record(
        self,
        record: ActionRecord,
        *,
        phase: str,
        outputs: dict[str, Any],
        error: ToolError | None = None,
    ) -> None:
        event_type_map = {
            "completed": "executor_completed",
            "failed": "executor_failed",
            "cancelled": "cancelled",
        }
        with self._lock:
            record.phase = phase
            record.outputs = outputs
            record.error = error
            record.finished_at = self._clock()
            if self._active_key == record.key:
                self._active_key = None
            ev_type = event_type_map.get(phase)
            if ev_type is not None and not record.terminal_event_queued:
                record.terminal_event_queued = True
                self._pending_events.append((record.emitter, ToolEvent(type=ev_type)))  # type: ignore[arg-type]

    # ── Start Actions ──────────────────────────────────────────────────

    def start_move_joints(
        self,
        key: ToolExecutionKey,
        emitter: ToolEventEmitter,
        *,
        joints_deg: list[float],
        vel_percent: float,
        acc_percent: float,
    ) -> ToolAccepted:
        safety = self._config.safety
        for idx, angle in enumerate(joints_deg):
            lo, hi = safety.joint_min_deg[idx], safety.joint_max_deg[idx]
            if not lo <= angle <= hi:
                raise ToolEndpointError(
                    ToolError(
                        code="HANS_JOINT_LIMIT_EXCEEDED",
                        message=f"joint[{idx}]={angle:.3f} deg outside safe range [{lo}, {hi}]",
                        retryable=False,
                        details={"joint_index": idx, "target_deg": angle, "min_deg": lo, "max_deg": hi},
                    )
                )
        if vel_percent > safety.max_joint_vel_percent:
            raise ToolEndpointError(
                ToolError(
                    code="HANS_SPEED_LIMIT_EXCEEDED",
                    message=f"vel_percent={vel_percent} exceeds configured cap {safety.max_joint_vel_percent}",
                    retryable=False,
                )
            )
        if acc_percent > safety.max_joint_acc_percent:
            raise ToolEndpointError(
                ToolError(
                    code="HANS_ACC_LIMIT_EXCEEDED",
                    message=f"acc_percent={acc_percent} exceeds configured cap {safety.max_joint_acc_percent}",
                    retryable=False,
                )
            )

        self._preflight_motion()
        record, is_new = self._reserve_action(key, "move_joints", emitter)
        if is_new:
            worker = threading.Thread(
                target=self._run_move_joints,
                args=(record, list(joints_deg), vel_percent, acc_percent),
                daemon=True,
                name=f"hans-movej-{key.invocation_id[:8]}",
            )
            worker.start()

        return ToolAccepted(
            details={
                "operation": "move_joints",
                "target_joints_deg": [round(v, 4) for v in joints_deg],
                "vel_percent": vel_percent,
                "acc_percent": acc_percent,
            }
        )

    def _run_move_joints(
        self,
        record: ActionRecord,
        target_deg: list[float],
        vel_percent: float,
        acc_percent: float,
    ) -> None:
        t0 = record.started_at
        try:
            self._driver.move_j(
                target_deg,
                vel=vel_percent,
                acc=acc_percent,
                wait=True,
                timeout_s=self._config.robot.motion_timeout_s,
                poll_s=self._config.robot.poll_interval_s,
                cancel_event=record.cancel_event,
            )
            pos = self._driver.read_act_pos()
            achieved_deg = [round(float(v), 4) for v in pos["joints_deg"]]
            tcp_mm_deg = [round(float(v), 4) for v in pos["tcp_mm_deg"]]
            max_err = max(abs(a - b) for a, b in zip(achieved_deg, target_deg))
            self._finish_record(
                record,
                phase="completed",
                outputs={
                    "target_joints_deg": [round(v, 4) for v in target_deg],
                    "achieved_joints_deg": achieved_deg,
                    "achieved_tcp_mm_deg": tcp_mm_deg,
                    "max_joint_error_deg": round(max_err, 4),
                    "elapsed_s": round(max(0.0, self._clock() - t0), 3),
                },
            )
        except MotionCancelledError:
            self._finish_record(
                record,
                phase="cancelled",
                outputs=self._best_effort_post_outputs(t0, target_joints_deg=target_deg),
            )
        except MotionUncertainError as exc:
            self._finish_record(
                record,
                phase="unknown",
                outputs={"elapsed_s": round(max(0.0, self._clock() - t0), 3)},
                error=ToolError(code="HANS_MOTION_OUTCOME_UNKNOWN", message=str(exc), retryable=False),
            )
        except Exception as exc:  # noqa: BLE001
            self._finish_record(
                record,
                phase="failed",
                outputs={"elapsed_s": round(max(0.0, self._clock() - t0), 3)},
                error=ToolError(code="HANS_MOVE_JOINTS_FAILED", message=str(exc), retryable=False),
            )

    def start_move_pose(
        self,
        key: ToolExecutionKey,
        emitter: ToolEventEmitter,
        *,
        pose_mm_deg: list[float],
        vel_mm_s: float,
        acc_mm_s2: float,
    ) -> ToolAccepted:
        safety = self._config.safety
        x, y, z = pose_mm_deg[0], pose_mm_deg[1], pose_mm_deg[2]
        for axis_name, val, lo, hi in zip(
            ("x_mm", "y_mm", "z_mm"),
            (x, y, z),
            safety.workspace_min_mm,
            safety.workspace_max_mm,
        ):
            if not lo <= val <= hi:
                raise ToolEndpointError(
                    ToolError(
                        code="HANS_WORKSPACE_LIMIT_EXCEEDED",
                        message=f"{axis_name}={val:.2f} mm outside safe workspace [{lo}, {hi}]",
                        retryable=False,
                        details={"axis": axis_name, "value_mm": val, "min_mm": lo, "max_mm": hi},
                    )
                )
        xy_radius = math.hypot(x, y)
        if xy_radius > safety.max_xy_radius_mm:
            raise ToolEndpointError(
                ToolError(
                    code="HANS_REACH_LIMIT_EXCEEDED",
                    message=f"horizontal reach {xy_radius:.1f} mm exceeds cap {safety.max_xy_radius_mm} mm",
                    retryable=False,
                    details={"xy_radius_mm": round(xy_radius, 2), "max_xy_radius_mm": safety.max_xy_radius_mm},
                )
            )
        if vel_mm_s > safety.max_linear_vel_mm_s:
            raise ToolEndpointError(
                ToolError(
                    code="HANS_SPEED_LIMIT_EXCEEDED",
                    message=f"vel_mm_s={vel_mm_s} exceeds configured cap {safety.max_linear_vel_mm_s}",
                    retryable=False,
                )
            )
        if acc_mm_s2 > safety.max_linear_acc_mm_s2:
            raise ToolEndpointError(
                ToolError(
                    code="HANS_ACC_LIMIT_EXCEEDED",
                    message=f"acc_mm_s2={acc_mm_s2} exceeds configured cap {safety.max_linear_acc_mm_s2}",
                    retryable=False,
                )
            )

        self._preflight_motion()
        record, is_new = self._reserve_action(key, "move_pose", emitter)
        if is_new:
            worker = threading.Thread(
                target=self._run_move_pose,
                args=(record, list(pose_mm_deg), vel_mm_s, acc_mm_s2),
                daemon=True,
                name=f"hans-movel-{key.invocation_id[:8]}",
            )
            worker.start()

        return ToolAccepted(
            details={
                "operation": "move_pose",
                "target_pose_mm_deg": [round(v, 4) for v in pose_mm_deg],
                "vel_mm_s": vel_mm_s,
                "acc_mm_s2": acc_mm_s2,
            }
        )

    def _run_move_pose(
        self,
        record: ActionRecord,
        target_pose: list[float],
        vel_mm_s: float,
        acc_mm_s2: float,
    ) -> None:
        t0 = record.started_at
        try:
            self._driver.move_l(
                target_pose,
                vel=vel_mm_s,
                acc=acc_mm_s2,
                wait=True,
                timeout_s=self._config.robot.motion_timeout_s,
                poll_s=self._config.robot.poll_interval_s,
                cancel_event=record.cancel_event,
            )
            pos = self._driver.read_act_pos()
            achieved_pose = [round(float(v), 4) for v in pos["tcp_mm_deg"]]
            achieved_deg = [round(float(v), 4) for v in pos["joints_deg"]]
            pos_err = math.sqrt(sum((a - b) ** 2 for a, b in zip(achieved_pose[:3], target_pose[:3])))
            self._finish_record(
                record,
                phase="completed",
                outputs={
                    "target_pose_mm_deg": [round(v, 4) for v in target_pose],
                    "achieved_tcp_mm_deg": achieved_pose,
                    "achieved_joints_deg": achieved_deg,
                    "position_error_mm": round(pos_err, 4),
                    "elapsed_s": round(max(0.0, self._clock() - t0), 3),
                },
            )
        except MotionCancelledError:
            self._finish_record(
                record,
                phase="cancelled",
                outputs=self._best_effort_post_outputs(t0, target_pose_mm_deg=target_pose),
            )
        except MotionUncertainError as exc:
            self._finish_record(
                record,
                phase="unknown",
                outputs={"elapsed_s": round(max(0.0, self._clock() - t0), 3)},
                error=ToolError(code="HANS_MOTION_OUTCOME_UNKNOWN", message=str(exc), retryable=False),
            )
        except Exception as exc:  # noqa: BLE001
            self._finish_record(
                record,
                phase="failed",
                outputs={"elapsed_s": round(max(0.0, self._clock() - t0), 3)},
                error=ToolError(code="HANS_MOVE_POSE_FAILED", message=str(exc), retryable=False),
            )

    def start_set_do(
        self,
        key: ToolExecutionKey,
        emitter: ToolEventEmitter,
        *,
        target: str,
        bit: int,
        value: bool,
    ) -> ToolAccepted:
        safety = self._config.safety
        if not safety.allow_io:
            raise ToolEndpointError(
                ToolError(
                    code="HANS_IO_DISABLED",
                    message="DO IO control is disabled by hans_e05.yaml (safety.allow_io=false)",
                    retryable=False,
                )
            )
        allowed = safety.allowed_end_do_bits if target == "end" else safety.allowed_box_do_bits
        if bit not in allowed:
            raise ToolEndpointError(
                ToolError(
                    code="HANS_DO_BIT_NOT_ALLOWED",
                    message=f"{target} DO bit {bit} is not in allowed bits {list(allowed)}",
                    retryable=False,
                )
            )

        record, is_new = self._reserve_action(key, "set_do", emitter)
        if is_new:
            worker = threading.Thread(
                target=self._run_set_do,
                args=(record, target, bit, value),
                daemon=True,
                name=f"hans-do-{key.invocation_id[:8]}",
            )
            worker.start()

        return ToolAccepted(
            details={"operation": "set_do", "target": target, "bit": bit, "value": value}
        )

    def _run_set_do(self, record: ActionRecord, target: str, bit: int, value: bool) -> None:
        t0 = record.started_at
        try:
            if target == "end":
                self._driver.set_end_do(bit, int(value))
            else:
                self._driver.set_box_do(bit, int(value))
            self._finish_record(
                record,
                phase="completed",
                outputs={
                    "target": target,
                    "bit": bit,
                    "value": value,
                    "elapsed_s": round(max(0.0, self._clock() - t0), 3),
                },
            )
        except Exception as exc:  # noqa: BLE001
            self._finish_record(
                record,
                phase="failed",
                outputs={
                    "target": target,
                    "bit": bit,
                    "value": value,
                    "elapsed_s": round(max(0.0, self._clock() - t0), 3),
                },
                error=ToolError(code="HANS_SET_DO_FAILED", message=str(exc), retryable=False),
            )

    def _best_effort_post_outputs(
        self,
        t0: float,
        *,
        target_joints_deg: list[float] | None = None,
        target_pose_mm_deg: list[float] | None = None,
    ) -> dict[str, Any]:
        out: dict[str, Any] = {"elapsed_s": round(max(0.0, self._clock() - t0), 3)}
        if target_joints_deg is not None:
            out["target_joints_deg"] = [round(v, 4) for v in target_joints_deg]
        if target_pose_mm_deg is not None:
            out["target_pose_mm_deg"] = [round(v, 4) for v in target_pose_mm_deg]
        try:
            pos = self._driver.read_act_pos()
            out["achieved_joints_deg"] = [round(float(v), 4) for v in pos["joints_deg"]]
            out["achieved_tcp_mm_deg"] = [round(float(v), 4) for v in pos["tcp_mm_deg"]]
        except Exception:
            pass
        return out

    # ── Status / Result / Cancel / Event Drain ─────────────────────────

    def get_status(self, key: ToolExecutionKey) -> ToolExecutionStatus:
        with self._lock:
            record = self._records.get(key)
            if record is None:
                raise ToolEndpointError(
                    ToolError(
                        code="HANS_UNKNOWN_EXECUTION",
                        message="no matching execution for invocation/attempt key",
                        retryable=False,
                    )
                )
            phase = record.phase
            error = record.error
            details = dict(record.outputs)
            details.setdefault("elapsed_s", round(max(0.0, self._clock() - record.started_at), 3))
        return ToolExecutionStatus(phase=phase, error=error, details=details)  # type: ignore[arg-type]

    def get_result(self, key: ToolExecutionKey) -> ToolResultResponse:
        with self._lock:
            record = self._records.get(key)
            if record is None:
                return ToolResultResponse(status="not_found")
            if record.phase not in TERMINAL_PHASES:
                return ToolResultResponse(status="pending")
            status_map = {
                "completed": "succeeded",
                "failed": "failed",
                "cancelled": "cancelled",
                "unknown": "unknown",
            }
            return ToolResultResponse(
                status="available",
                result=ToolResult(
                    status=status_map[record.phase],  # type: ignore[arg-type]
                    outputs=dict(record.outputs),
                    error=record.error,
                ),
            )

    def cancel(self, key: ToolExecutionKey, *, cancellable: bool) -> ToolControlResponse:
        if not cancellable:
            return ToolControlResponse(command="cancel", status="unsupported")
        with self._lock:
            record = self._records.get(key)
            if record is None:
                return ToolControlResponse(
                    command="cancel",
                    status="rejected",
                    error=ToolError(
                        code="HANS_UNKNOWN_EXECUTION",
                        message="no matching execution to cancel",
                        retryable=False,
                    ),
                )
            if record.phase in TERMINAL_PHASES:
                return ToolControlResponse(command="cancel", status="terminal")
            record.phase = "stopping"
            record.cancel_event.set()
        return ToolControlResponse(command="cancel", status="accepted", details={"stop_command": "GrpStop"})

    def drain_pending_events(self) -> list[tuple[ToolEventEmitter, ToolEvent]]:
        out: list[tuple[ToolEventEmitter, ToolEvent]] = []
        with self._lock:
            while self._pending_events:
                out.append(self._pending_events.popleft())
        return out

    def shutdown(self) -> None:
        has_active = False
        with self._lock:
            if self._active_key is not None:
                rec = self._records.get(self._active_key)
                if rec is not None and rec.phase not in TERMINAL_PHASES:
                    rec.cancel_event.set()
                    has_active = True
        if has_active:
            try:
                self._driver.grp_stop()
            except Exception:
                pass
        try:
            self._driver.close()
        except Exception:
            pass
