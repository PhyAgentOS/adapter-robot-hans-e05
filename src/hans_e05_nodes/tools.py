"""Forge ToolEndpoint operations for Han's Robot E05-L Pro."""

from __future__ import annotations

import math
import uuid
from typing import Any

from forge_tool import (
    TOOL_ENDPOINT_PROTOCOL,
    ToolAccepted,
    ToolContext,
    ToolControlResponse,
    ToolEndpointDescriptor,
    ToolEndpointError,
    ToolEndpointHandler,
    ToolError,
    ToolEventEmitter,
    ToolExecutionKey,
    ToolExecutionStatus,
    ToolOperationDescriptor,
    ToolRequest,
    ToolResult,
    ToolResultResponse,
)
from forge_tool.dora import DoraEventSink, DoraToolEndpointBinding

from .service import HansE05Service, ServiceError

OP_READ_STATE = "read_state"
OP_MOVE_JOINTS = "move_joints"
OP_MOVE_POSE = "move_pose"
OP_SET_DO = "set_do"


def _reject_unexpected(arguments: dict[str, Any], allowed: set[str], op_name: str) -> None:
    unexpected = sorted(set(arguments) - allowed)
    if unexpected:
        raise ToolEndpointError(
            ToolError(
                code="HANS_INVALID_ARGUMENT",
                message=f"{op_name} received unexpected arguments: {unexpected}",
                retryable=False,
                details={"allowed": sorted(allowed), "unexpected": unexpected},
            )
        )


def _require_float_list(value: Any, length: int, field_name: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != length:
        raise ToolEndpointError(
            ToolError(
                code="HANS_INVALID_ARGUMENT",
                message=f"{field_name} must be an array of {length} finite numbers",
                retryable=False,
            )
        )
    out: list[float] = []
    for idx, item in enumerate(value):
        if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(float(item)):
            raise ToolEndpointError(
                ToolError(
                    code="HANS_INVALID_ARGUMENT",
                    message=f"{field_name}[{idx}] must be a finite number",
                    retryable=False,
                )
            )
        out.append(float(item))
    return out


def _optional_positive_float(arguments: dict[str, Any], name: str, default: float) -> float:
    if name not in arguments or arguments[name] is None:
        return default
    raw = arguments[name]
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ToolEndpointError(
            ToolError(code="HANS_INVALID_ARGUMENT", message=f"{name} must be a positive number", retryable=False)
        )
    val = float(raw)
    if not math.isfinite(val) or val <= 0.0:
        raise ToolEndpointError(
            ToolError(code="HANS_INVALID_ARGUMENT", message=f"{name} must be a positive finite number", retryable=False)
        )
    return val


class ReadStateQuery:
    """robot.read_state: pure read-only query of E05-L Pro joints, TCP pose, and safety flags."""

    def __init__(self, service: HansE05Service) -> None:
        self._service = service

    async def query(self, request: ToolRequest, context: ToolContext) -> ToolResult:
        _reject_unexpected(dict(request.arguments), set(), OP_READ_STATE)
        try:
            outputs = self._service.read_state()
        except ServiceError as exc:
            return ToolResult(status="failed", error=exc.error)
        return ToolResult(status="succeeded", outputs=outputs)


class MoveJointsAction:
    """motion.move_joints: joint-space MoveJ via Han's HRIF controller."""

    def __init__(self, service: HansE05Service) -> None:
        self._service = service

    async def start(
        self,
        request: ToolRequest,
        context: ToolContext,
        events: ToolEventEmitter,
    ) -> ToolAccepted:
        args = dict(request.arguments)
        _reject_unexpected(args, {"joints_deg", "vel_percent", "acc_percent"}, OP_MOVE_JOINTS)
        if "joints_deg" not in args:
            raise ToolEndpointError(
                ToolError(code="HANS_INVALID_ARGUMENT", message="move_joints requires joints_deg", retryable=False)
            )
        joints_deg = _require_float_list(args["joints_deg"], 6, "joints_deg")
        safety = self._service.config.safety
        vel_percent = _optional_positive_float(args, "vel_percent", safety.default_joint_vel_percent)
        acc_percent = _optional_positive_float(args, "acc_percent", safety.default_joint_acc_percent)
        return self._service.start_move_joints(
            context.execution_key,
            events,
            joints_deg=joints_deg,
            vel_percent=vel_percent,
            acc_percent=acc_percent,
        )

    async def cancel(self, key: ToolExecutionKey, reason: str | None = None) -> ToolControlResponse:
        return self._service.cancel(key, cancellable=True)

    async def status(self, key: ToolExecutionKey) -> ToolExecutionStatus:
        return self._service.get_status(key)

    async def result(self, key: ToolExecutionKey) -> ToolResultResponse:
        return self._service.get_result(key)


class MovePoseAction:
    """motion.move_pose: Cartesian linear MoveL via Han's HRIF controller."""

    def __init__(self, service: HansE05Service) -> None:
        self._service = service

    async def start(
        self,
        request: ToolRequest,
        context: ToolContext,
        events: ToolEventEmitter,
    ) -> ToolAccepted:
        args = dict(request.arguments)
        _reject_unexpected(args, {"pose_mm_deg", "vel_mm_s", "acc_mm_s2"}, OP_MOVE_POSE)
        if "pose_mm_deg" not in args:
            raise ToolEndpointError(
                ToolError(code="HANS_INVALID_ARGUMENT", message="move_pose requires pose_mm_deg", retryable=False)
            )
        pose_mm_deg = _require_float_list(args["pose_mm_deg"], 6, "pose_mm_deg")
        safety = self._service.config.safety
        vel_mm_s = _optional_positive_float(args, "vel_mm_s", safety.default_linear_vel_mm_s)
        acc_mm_s2 = _optional_positive_float(args, "acc_mm_s2", safety.default_linear_acc_mm_s2)
        return self._service.start_move_pose(
            context.execution_key,
            events,
            pose_mm_deg=pose_mm_deg,
            vel_mm_s=vel_mm_s,
            acc_mm_s2=acc_mm_s2,
        )

    async def cancel(self, key: ToolExecutionKey, reason: str | None = None) -> ToolControlResponse:
        return self._service.cancel(key, cancellable=True)

    async def status(self, key: ToolExecutionKey) -> ToolExecutionStatus:
        return self._service.get_status(key)

    async def result(self, key: ToolExecutionKey) -> ToolResultResponse:
        return self._service.get_result(key)


class SetDoAction:
    """io.set_do: end-effector or control-box digital output (e.g. suction solenoid)."""

    def __init__(self, service: HansE05Service) -> None:
        self._service = service

    async def start(
        self,
        request: ToolRequest,
        context: ToolContext,
        events: ToolEventEmitter,
    ) -> ToolAccepted:
        args = dict(request.arguments)
        _reject_unexpected(args, {"target", "bit", "value"}, OP_SET_DO)
        target = args.get("target")
        if target not in ("end", "box"):
            raise ToolEndpointError(
                ToolError(code="HANS_INVALID_ARGUMENT", message="target must be 'end' or 'box'", retryable=False)
            )
        bit = args.get("bit")
        if isinstance(bit, bool) or not isinstance(bit, int) or not 0 <= bit <= 15:
            raise ToolEndpointError(
                ToolError(code="HANS_INVALID_ARGUMENT", message="bit must be an integer in [0, 15]", retryable=False)
            )
        value = args.get("value")
        if not isinstance(value, bool):
            raise ToolEndpointError(
                ToolError(code="HANS_INVALID_ARGUMENT", message="value must be a boolean", retryable=False)
            )
        return self._service.start_set_do(
            context.execution_key,
            events,
            target=target,
            bit=bit,
            value=value,
        )

    async def cancel(self, key: ToolExecutionKey, reason: str | None = None) -> ToolControlResponse:
        return self._service.cancel(key, cancellable=False)

    async def status(self, key: ToolExecutionKey) -> ToolExecutionStatus:
        return self._service.get_status(key)

    async def result(self, key: ToolExecutionKey) -> ToolResultResponse:
        return self._service.get_result(key)


def create_arm_descriptor(endpoint_id: str) -> ToolEndpointDescriptor:
    return ToolEndpointDescriptor(
        protocol_version=TOOL_ENDPOINT_PROTOCOL,
        endpoint_id=endpoint_id,
        operations=(
            ToolOperationDescriptor(
                name=OP_READ_STATE,
                semantics="query",
                cancellable=False,
                stoppable=False,
                status_supported=False,
                max_concurrency=1,
            ),
            ToolOperationDescriptor(
                name=OP_MOVE_JOINTS,
                semantics="action",
                cancellable=True,
                stoppable=False,
                status_supported=True,
                max_concurrency=1,
            ),
            ToolOperationDescriptor(
                name=OP_MOVE_POSE,
                semantics="action",
                cancellable=True,
                stoppable=False,
                status_supported=True,
                max_concurrency=1,
            ),
            ToolOperationDescriptor(
                name=OP_SET_DO,
                semantics="action",
                cancellable=False,
                stoppable=False,
                status_supported=True,
                max_concurrency=1,
            ),
        ),
    )


def create_arm_binding(
    service: HansE05Service,
    *,
    endpoint_id: str,
    endpoint_instance_id: str | None = None,
    event_sink: DoraEventSink | None = None,
) -> DoraToolEndpointBinding:
    handler = ToolEndpointHandler(
        create_arm_descriptor(endpoint_id),
        endpoint_instance_id=str(uuid.uuid4()) if endpoint_instance_id is None else endpoint_instance_id,
        operations={
            OP_READ_STATE: ReadStateQuery(service),
            OP_MOVE_JOINTS: MoveJointsAction(service),
            OP_MOVE_POSE: MovePoseAction(service),
            OP_SET_DO: SetDoAction(service),
        },
    )
    return DoraToolEndpointBinding(handler, event_sink=event_sink)
