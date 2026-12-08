# Han's Robot Elfin E05-L Pro — Joint Specification

## 1. Joint Order, Units, and Limits

The E05-L Pro is a 6-axis revolute industrial robot arm. The HRIF TCP protocol (`port 10003`) reports and commands joint angles in **degrees** (`joints_deg`), while `robot.read_state` also provides **radians** (`joints_rad`) and MuJoCo (`assets/mjcf/hans_e05_lpro.xml`) uses **radians**.

| Index | URDF Joint | MJCF Joint | HRIF Axis | URDF / MJCF Limits (rad / deg) | Adapter Default Safe Limits (`hans_e05.yaml`) | Zero & Direction |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | `elfin_joint1` | `joint1` | `J1` | `[-3.14, +3.14]` rad (`±179.9°`) | `[-355.0, +355.0]°` | Base Z-axis CCW |
| 1 | `elfin_joint2` | `joint2` | `J2` | `[-2.35, +2.35]` rad (`±134.6°`) | `[-135.0, +135.0]°` | Shoulder pitch |
| 2 | `elfin_joint3` | `joint3` | `J3` | `[-2.61, +2.61]` rad (`±149.5°`) | `[-153.0, +153.0]°` | Elbow pitch |
| 3 | `elfin_joint4` | `joint4` | `J4` | `[-3.14, +3.14]` rad (`±179.9°`) | `[-355.0, +355.0]°` | Forearm roll |
| 4 | `elfin_joint5` | `joint5` | `J5` | `[-2.56, +2.56]` rad (`±146.7°`) | `[-180.0, +180.0]°` | Wrist pitch |
| 5 | `elfin_joint6` | `joint6` | `J6` | `[-3.14, +3.14]` rad (`±179.9°`) | `[-355.0, +355.0]°` | Tool flange roll |

> Tighten `joint_min_deg` / `joint_max_deg` and `workspace_min_mm` / `workspace_max_mm` in `skill-template/profiles/hans_e05_real/hans_e05.yaml` to match the physical workcell clearance before enabling motion.

## 2. Cartesian Convention (Base Frame)

- **Position**: `[X, Y, Z]` in millimeters (`tcp_mm_deg`) and meters (`tcp_pose_m_deg`).
- **Orientation**: `[Rx, Ry, Rz]` in degrees using Han's Robot official **extrinsic XYZ Euler** convention:
  `R = Rz(Rz) @ Ry(Ry) @ Rx(Rx)` (implemented in `src/hans_e05_nodes/driver.py`).
- **Frames** (`gateway.yaml`): `base` (`hans_base`) and `tcp` (`hans_tcp`), right-handed (`forward: +X`, `left: +Y`, `up: +Z`).

## 3. End-Effector I/O

- Digital outputs are exposed via `io.set_do`:
  - `target: "end"` → HRIF `SetEndDO` (default allowlist bits `[0, 1, 2, 3]`)
  - `target: "box"` → HRIF `SetBoxDO` (default allowlist bits `[0, 1, 2, 3, 4, 5, 6, 7]`)
