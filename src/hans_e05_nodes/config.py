"""Strict YAML configuration loader for the Han's E05-L Pro PAOS node."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    """Raised when hans_e05.yaml is malformed."""


@dataclass(frozen=True)
class RobotConnectionConfig:
    ip: str
    port: int
    rbt_id: int
    socket_timeout_s: float
    motion_timeout_s: float
    poll_interval_s: float


@dataclass(frozen=True)
class SafetyLimitsConfig:
    allow_motion: bool
    allow_io: bool
    default_joint_vel_percent: float
    max_joint_vel_percent: float
    default_joint_acc_percent: float
    max_joint_acc_percent: float
    default_linear_vel_mm_s: float
    max_linear_vel_mm_s: float
    default_linear_acc_mm_s2: float
    max_linear_acc_mm_s2: float
    joint_min_deg: tuple[float, float, float, float, float, float]
    joint_max_deg: tuple[float, float, float, float, float, float]
    workspace_min_mm: tuple[float, float, float]
    workspace_max_mm: tuple[float, float, float]
    max_xy_radius_mm: float
    allowed_end_do_bits: tuple[int, ...]
    allowed_box_do_bits: tuple[int, ...]


@dataclass(frozen=True)
class RegistrationConfig:
    enabled: bool
    response_timeout_ms: int
    initial_backoff_ms: int
    max_backoff_ms: int


@dataclass(frozen=True)
class HansNodeConfig:
    endpoint_id: str
    robot: RobotConnectionConfig
    safety: SafetyLimitsConfig
    registration: RegistrationConfig


def _mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{label} must be a mapping")
    return value


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    if name not in data:
        raise ConfigError(f"missing required section: {name}")
    return _mapping(data[name], name)


def _finite(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{label} must be a number")
    out = float(value)
    if not math.isfinite(out):
        raise ConfigError(f"{label} must be finite")
    return out


def _positive(value: Any, label: str) -> float:
    out = _finite(value, label)
    if out <= 0.0:
        raise ConfigError(f"{label} must be > 0")
    return out


def _pos_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ConfigError(f"{label} must be a positive integer")
    return value


def _nonneg_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConfigError(f"{label} must be a non-negative integer")
    return value


def _bool(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(f"{label} must be a boolean")
    return value


def _float_tuple(value: Any, length: int, label: str) -> tuple[float, ...]:
    if not isinstance(value, (list, tuple)) or len(value) != length:
        raise ConfigError(f"{label} must be a list of {length} numbers")
    return tuple(_finite(v, f"{label}[{i}]") for i, v in enumerate(value))


def _int_tuple(value: Any, label: str) -> tuple[int, ...]:
    if not isinstance(value, (list, tuple)):
        raise ConfigError(f"{label} must be a list of integers")
    out: list[int] = []
    for i, v in enumerate(value):
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 15:
            raise ConfigError(f"{label}[{i}] must be an integer in [0, 15]")
        out.append(v)
    return tuple(out)


def load_config(path: Path) -> HansNodeConfig:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"cannot read config {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(f"invalid YAML in {path}: {exc}") from exc

    root = _mapping(raw, "config root")
    endpoint_id = str(root.get("endpoint_id", "robot.hans_e05")).strip()
    if not endpoint_id:
        raise ConfigError("endpoint_id must be non-empty")

    r_sec = _section(root, "robot")
    ip = os.environ.get("HANS_E05_IP", str(r_sec.get("ip", "192.168.10.10"))).strip()
    port_raw = os.environ.get("HANS_E05_PORT")
    port = _pos_int(int(port_raw) if port_raw else r_sec.get("port", 10003), "robot.port")
    rbt_id = _nonneg_int(r_sec.get("rbt_id", 0), "robot.rbt_id")
    robot = RobotConnectionConfig(
        ip=ip,
        port=port,
        rbt_id=rbt_id,
        socket_timeout_s=_positive(r_sec.get("socket_timeout_s", 3.0), "robot.socket_timeout_s"),
        motion_timeout_s=_positive(r_sec.get("motion_timeout_s", 45.0), "robot.motion_timeout_s"),
        poll_interval_s=_positive(r_sec.get("poll_interval_s", 0.08), "robot.poll_interval_s"),
    )

    s_sec = _section(root, "safety")
    j_min = _float_tuple(s_sec.get("joint_min_deg", [-355.0] * 6), 6, "safety.joint_min_deg")
    j_max = _float_tuple(s_sec.get("joint_max_deg", [355.0] * 6), 6, "safety.joint_max_deg")
    for idx in range(6):
        if j_min[idx] >= j_max[idx]:
            raise ConfigError(f"safety.joint_min_deg[{idx}] must be < joint_max_deg[{idx}]")

    ws_min = _float_tuple(s_sec.get("workspace_min_mm", [-900.0, -900.0, 50.0]), 3, "safety.workspace_min_mm")
    ws_max = _float_tuple(s_sec.get("workspace_max_mm", [900.0, 900.0, 1100.0]), 3, "safety.workspace_max_mm")
    for idx in range(3):
        if ws_min[idx] >= ws_max[idx]:
            raise ConfigError(f"safety.workspace_min_mm[{idx}] must be < workspace_max_mm[{idx}]")

    safety = SafetyLimitsConfig(
        allow_motion=_bool(s_sec.get("allow_motion", True), "safety.allow_motion"),
        allow_io=_bool(s_sec.get("allow_io", True), "safety.allow_io"),
        default_joint_vel_percent=_positive(s_sec.get("default_joint_vel_percent", 15.0), "safety.default_joint_vel_percent"),
        max_joint_vel_percent=_positive(s_sec.get("max_joint_vel_percent", 30.0), "safety.max_joint_vel_percent"),
        default_joint_acc_percent=_positive(s_sec.get("default_joint_acc_percent", 30.0), "safety.default_joint_acc_percent"),
        max_joint_acc_percent=_positive(s_sec.get("max_joint_acc_percent", 60.0), "safety.max_joint_acc_percent"),
        default_linear_vel_mm_s=_positive(s_sec.get("default_linear_vel_mm_s", 50.0), "safety.default_linear_vel_mm_s"),
        max_linear_vel_mm_s=_positive(s_sec.get("max_linear_vel_mm_s", 150.0), "safety.max_linear_vel_mm_s"),
        default_linear_acc_mm_s2=_positive(s_sec.get("default_linear_acc_mm_s2", 100.0), "safety.default_linear_acc_mm_s2"),
        max_linear_acc_mm_s2=_positive(s_sec.get("max_linear_acc_mm_s2", 300.0), "safety.max_linear_acc_mm_s2"),
        joint_min_deg=j_min,  # type: ignore[arg-type]
        joint_max_deg=j_max,  # type: ignore[arg-type]
        workspace_min_mm=ws_min,  # type: ignore[arg-type]
        workspace_max_mm=ws_max,  # type: ignore[arg-type]
        max_xy_radius_mm=_positive(s_sec.get("max_xy_radius_mm", 920.0), "safety.max_xy_radius_mm"),
        allowed_end_do_bits=_int_tuple(s_sec.get("allowed_end_do_bits", [0, 1, 2, 3]), "safety.allowed_end_do_bits"),
        allowed_box_do_bits=_int_tuple(s_sec.get("allowed_box_do_bits", [0, 1, 2, 3, 4, 5, 6, 7]), "safety.allowed_box_do_bits"),
    )

    if safety.default_joint_vel_percent > safety.max_joint_vel_percent:
        raise ConfigError("default_joint_vel_percent exceeds max_joint_vel_percent")
    if safety.default_joint_acc_percent > safety.max_joint_acc_percent:
        raise ConfigError("default_joint_acc_percent exceeds max_joint_acc_percent")
    if safety.default_linear_vel_mm_s > safety.max_linear_vel_mm_s:
        raise ConfigError("default_linear_vel_mm_s exceeds max_linear_vel_mm_s")
    if safety.default_linear_acc_mm_s2 > safety.max_linear_acc_mm_s2:
        raise ConfigError("default_linear_acc_mm_s2 exceeds max_linear_acc_mm_s2")

    reg_sec = _mapping(root.get("registration", {}), "registration")
    registration = RegistrationConfig(
        enabled=_bool(reg_sec.get("enabled", True), "registration.enabled"),
        response_timeout_ms=_pos_int(reg_sec.get("response_timeout_ms", 1000), "registration.response_timeout_ms"),
        initial_backoff_ms=_pos_int(reg_sec.get("initial_backoff_ms", 200), "registration.initial_backoff_ms"),
        max_backoff_ms=_pos_int(reg_sec.get("max_backoff_ms", 2000), "registration.max_backoff_ms"),
    )

    return HansNodeConfig(
        endpoint_id=endpoint_id,
        robot=robot,
        safety=safety,
        registration=registration,
    )
