"""Thread-safe Han's Robot Elfin E05-L Pro HRIF TCP/IP (10003) driver.

Key properties:
- Thread-safe socket access (Lock around every HRIF request/response round-trip)
- Automatic reconnect on stale/broken TCP socket
- Interruptible wait_motion_done(cancel_event=...) that issues GrpStop immediately
- Clean Protocol interface for deterministic offline unit testing
"""

from __future__ import annotations

import math
import socket
import threading
import time
from typing import Protocol, Sequence

import numpy as np


def euler_xyz_extrinsic_to_mat(rx_deg: float, ry_deg: float, rz_deg: float) -> np.ndarray:
    """Han's Robot extrinsic XYZ Euler angles (deg) -> 3x3 rotation matrix: R = Rz @ Ry @ Rx."""
    rx, ry, rz = math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]], dtype=np.float64)
    Ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float64)
    Rz = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    return Rz @ Ry @ Rx


def mat_to_euler_xyz_extrinsic(R: np.ndarray) -> tuple[float, float, float]:
    """3x3 rotation matrix -> Han's Robot extrinsic XYZ Euler angles (deg)."""
    R = np.asarray(R, dtype=np.float64)
    sy = -float(np.clip(R[2, 0], -1.0, 1.0))
    ry = math.asin(sy)
    cy = math.cos(ry)
    if abs(cy) > 1e-7:
        rx = math.atan2(float(R[2, 1]), float(R[2, 2]))
        rz = math.atan2(float(R[1, 0]), float(R[0, 0]))
    else:
        rx = math.atan2(-float(R[1, 2]), float(R[1, 1]))
        rz = 0.0
    return math.degrees(rx), math.degrees(ry), math.degrees(rz)


def pose_mm_deg_to_T(pose6: Sequence[float]) -> np.ndarray:
    """[X_mm, Y_mm, Z_mm, Rx_deg, Ry_deg, Rz_deg] -> 4x4 homogeneous matrix (meters)."""
    x, y, z, rx, ry, rz = [float(v) for v in pose6]
    T = np.eye(4, dtype=np.float64)
    T[:3, :3] = euler_xyz_extrinsic_to_mat(rx, ry, rz)
    T[:3, 3] = [x / 1000.0, y / 1000.0, z / 1000.0]
    return T


class MotionCancelledError(RuntimeError):
    """Raised when a running motion is cancelled via GrpStop."""


class MotionUncertainError(RuntimeError):
    """Raised when execution outcome cannot be verified (timeout / dropped connection)."""


class HansDriverProtocol(Protocol):
    def connect(self) -> object: ...
    def close(self) -> None: ...
    def read_model(self) -> str: ...
    def read_fsm(self) -> int: ...
    def read_state(self) -> dict: ...
    def read_act_pos(self) -> dict: ...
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
    ) -> None: ...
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
    ) -> None: ...
    def grp_stop(self) -> None: ...
    def set_end_do(self, bit: int, val: int) -> None: ...
    def set_box_do(self, bit: int, val: int) -> None: ...


class HansE05Robot:
    """Thread-safe HRIF TCP client for Han's Robot Elfin E05-L Pro."""

    def __init__(
        self,
        ip: str = "192.168.10.10",
        port: int = 10003,
        rbt_id: int = 0,
        timeout: float = 3.0,
    ) -> None:
        self.ip = ip
        self.port = int(port)
        self.rbt_id = int(rbt_id)
        self.timeout = float(timeout)
        self._sock: socket.socket | None = None
        self._lock = threading.Lock()

    def _connect_locked(self) -> None:
        if self._sock is None:
            sock = socket.create_connection((self.ip, self.port), timeout=self.timeout)
            sock.settimeout(self.timeout)
            self._sock = sock

    def _close_locked(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            finally:
                self._sock = None

    def connect(self) -> "HansE05Robot":
        with self._lock:
            self._connect_locked()
        return self

    def close(self) -> None:
        with self._lock:
            self._close_locked()

    def _exchange_once_locked(self, cmd: str) -> list[str]:
        self._connect_locked()
        assert self._sock is not None
        self._sock.sendall(cmd.encode("ascii"))
        chunks: list[str] = []
        while True:
            data = self._sock.recv(4096)
            if not data:
                raise ConnectionError("Han's controller closed TCP connection")
            chunks.append(data.decode("ascii", errors="replace"))
            joined = "".join(chunks)
            if ";" in joined:
                break
        raw = joined.split(";")[0].strip()
        parts = [p.strip() for p in raw.split(",") if p.strip() != ""]
        if len(parts) < 2 or parts[1] != "OK":
            raise RuntimeError(f"HRIF command failed: cmd={cmd!r} resp={raw!r}")
        return parts[2:]

    def _send(self, cmd: str, *, retry_on_broken_pipe: bool = False) -> list[str]:
        if not cmd.endswith(";"):
            cmd = cmd + ";"
        with self._lock:
            try:
                return self._exchange_once_locked(cmd)
            except (OSError, ConnectionError):
                self._close_locked()
                if not retry_on_broken_pipe:
                    raise
                return self._exchange_once_locked(cmd)

    def read_model(self) -> str:
        return self._send(f"ReadRobotModel,{self.rbt_id},;", retry_on_broken_pipe=True)[0]

    def read_fsm(self) -> int:
        return int(self._send(f"ReadCurFSM,{self.rbt_id},;", retry_on_broken_pipe=True)[0])

    def read_state(self) -> dict:
        vals = [int(v) for v in self._send(f"ReadRobotState,{self.rbt_id},;", retry_on_broken_pipe=True)]
        keys = [
            "moving", "enabled", "error", "error_code", "error_axis",
            "breaking", "paused", "estop", "safety_guard", "electrified",
            "box_connected", "waypoint_done", "in_pos",
        ]
        out = {k: vals[i] for i, k in enumerate(keys) if i < len(vals)}
        out["raw"] = vals
        return out

    def read_act_pos(self) -> dict:
        vals = [float(v) for v in self._send(f"ReadActPos,{self.rbt_id},;", retry_on_broken_pipe=True)]
        if len(vals) < 12:
            raise RuntimeError(f"ReadActPos returned too few fields: {len(vals)}")
        j_deg = vals[0:6]
        tcp_mm_deg = vals[6:12]
        tcp_off = vals[12:18] if len(vals) >= 18 else [0.0] * 6
        ucs_off = vals[18:24] if len(vals) >= 24 else [0.0] * 6
        return {
            "joints_deg": j_deg,
            "joints_rad": [math.radians(a) for a in j_deg],
            "tcp_mm_deg": tcp_mm_deg,
            "T_base_tcp": pose_mm_deg_to_T(tcp_mm_deg),
            "tcp_offset_mm_deg": tcp_off,
            "ucs_mm_deg": ucs_off,
        }

    def grp_stop(self) -> None:
        """Issue immediate group stop to halt any active motion."""
        self._send(f"GrpStop,{self.rbt_id},;", retry_on_broken_pipe=True)

    def wait_motion_done(
        self,
        *,
        timeout_s: float = 45.0,
        poll_s: float = 0.08,
        cancel_event: threading.Event | None = None,
    ) -> None:
        t0 = time.monotonic()
        stop_sent = False
        # Brief settle so the controller transitions moving=0 -> moving=1
        initial_sleep = min(0.12, poll_s)
        if cancel_event is not None:
            cancel_event.wait(initial_sleep)
        else:
            time.sleep(initial_sleep)

        while time.monotonic() - t0 < timeout_s:
            if cancel_event is not None and cancel_event.is_set() and not stop_sent:
                try:
                    self.grp_stop()
                    stop_sent = True
                except Exception as exc:
                    raise MotionUncertainError(
                        f"failed to send GrpStop during cancellation: {exc}"
                    ) from exc

            try:
                st = self.read_state()
            except Exception as exc:
                raise MotionUncertainError(
                    f"lost robot telemetry during motion: {exc}"
                ) from exc

            if st.get("error", 0) or st.get("estop", 0) or st.get("safety_guard", 0):
                if stop_sent:
                    raise MotionCancelledError(f"motion stopped with controller state={st}")
                raise RuntimeError(f"robot stopped abnormally: state={st}")

            if not st.get("moving", 0) and (stop_sent or st.get("in_pos", 1)):
                if stop_sent:
                    raise MotionCancelledError("motion stopped by cancel request (GrpStop)")
                return

            if cancel_event is not None:
                cancel_event.wait(poll_s)
            else:
                time.sleep(poll_s)

        if stop_sent:
            raise MotionUncertainError(
                f"GrpStop sent but robot did not confirm standstill within {timeout_s:.1f}s"
            )
        try:
            self.grp_stop()
        except Exception:
            pass
        raise MotionUncertainError(
            f"motion timed out after {timeout_s:.1f}s; GrpStop issued, outcome uncertain"
        )

    def move_j(
        self,
        joints_deg: Sequence[float],
        *,
        vel: float = 15.0,
        acc: float = 30.0,
        radius: float = 0.0,
        wait: bool = True,
        timeout_s: float = 45.0,
        poll_s: float = 0.08,
        cancel_event: threading.Event | None = None,
    ) -> None:
        j = [float(v) for v in joints_deg]
        cmd = (
            f"MoveJ,{self.rbt_id},"
            f"0,0,0,0,0,0,"
            f"{j[0]:.3f},{j[1]:.3f},{j[2]:.3f},{j[3]:.3f},{j[4]:.3f},{j[5]:.3f},"
            f"TCP,Base,{vel:.2f},{acc:.2f},{radius:.2f},0,0,0,0,0,;"
        )
        self._send(cmd, retry_on_broken_pipe=False)
        if wait:
            self.wait_motion_done(timeout_s=timeout_s, poll_s=poll_s, cancel_event=cancel_event)

    def move_l(
        self,
        pose_mm_deg: Sequence[float],
        *,
        vel: float = 50.0,
        acc: float = 100.0,
        radius: float = 0.0,
        wait: bool = True,
        timeout_s: float = 45.0,
        poll_s: float = 0.08,
        cancel_event: threading.Event | None = None,
    ) -> None:
        p = [float(v) for v in pose_mm_deg]
        cur = self.read_act_pos()["joints_deg"]
        cmd = (
            f"MoveL,{self.rbt_id},"
            f"{p[0]:.3f},{p[1]:.3f},{p[2]:.3f},{p[3]:.3f},{p[4]:.3f},{p[5]:.3f},"
            f"{cur[0]:.3f},{cur[1]:.3f},{cur[2]:.3f},{cur[3]:.3f},{cur[4]:.3f},{cur[5]:.3f},"
            f"TCP,Base,{vel:.2f},{acc:.2f},{radius:.2f},1,0,0,0,0,;"
        )
        self._send(cmd, retry_on_broken_pipe=False)
        if wait:
            self.wait_motion_done(timeout_s=timeout_s, poll_s=poll_s, cancel_event=cancel_event)

    def set_end_do(self, bit: int, val: int) -> None:
        self._send(f"SetEndDO,{self.rbt_id},{int(bit)},{int(bool(val))},;", retry_on_broken_pipe=False)

    def set_box_do(self, bit: int, val: int) -> None:
        self._send(f"SetBoxDO,{self.rbt_id},{int(bit)},{int(bool(val))},;", retry_on_broken_pipe=False)
