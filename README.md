# adapter-robot-hans-e05

[中文文档](README_zh.md)

PhyAgentOS **Forge 2 / Dora 1.x** (`dora-rs==1.0.1`, `forge-tool==2.1.0`, `forge-msgs==2.2.0`, `forge-common==2.1.0`) robot adapter, kinematic/simulation assets, and Skill template (`hans-e05-arm 2.0.0`) for the **Han's Robot (Huayan Robotics) Elfin E05-L Pro** 6-axis industrial arm.

---

## 1. Robot Model and Configuration

- **Model**: Han's Robot / Huayan Robotics **Elfin E05-L Pro** (`elfin5_l`, 6-DoF revolute industrial manipulator, nominal reach 950 mm, payload 5 kg).
- **Control Interface**: Native controller HRIF ASCII TCP/IP on port `10003` (default `192.168.10.10:10003`, overridable via `HANS_E05_IP` / `HANS_E05_PORT`).
- **Forge 2 Nodes Provided**:
  - `hans_e05_nodes.main` (`robots_hans_e05`): PAOS Forge 2 **ToolEndpoint** (`robot.hans_e05`) exposing `robot.read_state`, `motion.move_joints`, `motion.move_pose`, and `io.set_do` to Forge Gateway `2.0.3`.
  - `hans_e05_nodes.robot_driver_node`: Standard Forge 2 **Robot Driver** publishing `forge_msgs.JointState` (rad) and consuming `forge_msgs.JointCommand` (rad) + `emergency_stop` + `end_effector_cmd`.

## 2. Model Assets (`assets/`)

- `assets/urdf/elfin5_l.urdf` & `assets/urdf/elfin5_l.urdf.xacro`: Canonical URDF/xacro (`huayan-robotics/elfin_model @ 84baf18`).
- `assets/meshes/elfin5_l/*.STL`: 8 link STL meshes (`elfin_base.STL`, `elfin_link1..6.STL`, `elfin_end_link.STL`).
- `assets/mjcf/hans_e05_lpro.xml` & `assets/mjcf/scene.xml`: MuJoCo 6-joint model and runnable scene (`timestep=0.002`, 6 position actuators, `overview` camera).
- `assets/glb/hans_e05_lpro.glb`: Self-contained glTF 2.0 binary for 3D/Web visualization.
- `assets/SHA256SUMS`: Integrity manifest verified by `(cd assets && sha256sum --check SHA256SUMS)`.

## 3. Joint Names, Order, Units, Limits, Zero, and Positive Directions

Canonical `actuator_order`: `["joint1", "joint2", "joint3", "joint4", "joint5", "joint6"]` (URDF: `elfin_joint1..elfin_joint6`).
Forge Robot Driver (`JointState`/`JointCommand`) and MuJoCo use **radians**; HRIF wire commands use **degrees** (`robot.read_state` returns both `joints_deg` and `joints_rad`).

| # | Name | URDF / MJCF Limit (rad) | Adapter Safe Default (deg) | Zero & Positive Direction |
| --- | --- | --- | --- | --- |
| 1 | `joint1` | `[-3.14, +3.14]` | `[-355, +355]` | Controller zero `0°`; base +Z CCW |
| 2 | `joint2` | `[-2.35, +2.35]` | `[-135, +135]` | Controller zero `0°`; shoulder pitch |
| 3 | `joint3` | `[-2.61, +2.61]` | `[-153, +153]` | Controller zero `0°`; elbow pitch |
| 4 | `joint4` | `[-3.14, +3.14]` | `[-355, +355]` | Controller zero `0°`; forearm roll |
| 5 | `joint5` | `[-2.56, +2.56]` | `[-180, +180]` | Controller zero `0°`; wrist pitch |
| 6 | `joint6` | `[-3.14, +3.14]` | `[-355, +355]` | Controller zero `0°`; flange roll |

Full details and Cartesian extrinsic XYZ Euler convention (`R = Rz @ Ry @ Rx`): [docs/joint_table.md](docs/joint_table.md).

## 4. End-Effector Specification

- Supports tool-flange digital output (`target="end"` → HRIF `SetEndDO`, default allowlist bits `[0, 1, 2, 3]`) and control-box digital output (`target="box"` → HRIF `SetBoxDO`, bits `[0..7]`), e.g. for pneumatic suction solenoid valves.
- Nominal URDF flange offset `t_ee = [0.0, 0.0, 0.1565] m` (`elfin_link6 -> elfin_end_link`); verify active controller TCP offset on site (see [docs/mdh.md](docs/mdh.md)).

## 5. SDK Installation and Connection

Zero proprietary SDK installation is required—the adapter uses Python standard-library TCP sockets against HRIF port `10003`.

```bash
uv sync --frozen --extra test
uv run python -m unittest discover -s tests -v
uv run python -m unittest discover -s scripts -p test_release_line.py -v
```

Configure controller network endpoint via `config/robot.example.yaml` / `skill-template/profiles/hans_e05_real/hans_e05.yaml` or env vars `HANS_E05_IP` and `HANS_E05_PORT`.

## 6. Minimal SDK Test Commands (`examples/01_sdk_tests/`)

```bash
# Strictly read-only live state telemetry (zero physical motion)
uv run python examples/01_sdk_tests/read_state.py --samples 3

# Orbbec camera link verification (read-only)
python examples/01_sdk_tests/camera_read.py

# Dry-run single-joint plan (pass --confirm-real only with operator at E-stop)
uv run python examples/01_sdk_tests/move_single_joint.py --joint 1 --delta-deg 1.0 --vel 5

# Dry-run end-effector DO toggle & safety GrpStop
uv run python examples/01_sdk_tests/gripper_open_close.py --target end --bit 0
uv run python examples/01_sdk_tests/safety_stop.py
```

## 7. Dora 1.x Node Test Commands (`examples/02_dora_tests/`)

```bash
# Offline Forge 2 (dora 1.0.1) fake-driver pub/sub + DO + camera topic test
DORA_PYTHON="$(uv run python -c 'import sys; print(sys.executable)')" \
  dora run examples/02_dora_tests/dataflow.yaml --stop-after 4

# Real E05-L Pro read-only Forge 2 state publisher test (allow_motion=false)
DORA_PYTHON="$(uv run python -c 'import sys; print(sys.executable)')" \
  dora run examples/02_dora_tests/dataflow.real.yaml --stop-after 4
```

## 8. Simulation Workflow Commands (`examples/03_workflows/sim_basic_motion/`)

```bash
# MuJoCo all-6-joint min -> max -> zero sweep + H.264 MP4 video export
MUJOCO_GL=osmesa uv run --extra test python examples/03_workflows/sim_basic_motion/offline_sim_sweep.py \
  --mode full --output-jsonl validation_output/sim_sweep_full.jsonl \
  --video validation_output/mujoco_sim_sweep.mp4

# Dora 1.x MuJoCo simulation workflow
DORA_PYTHON="$(uv run --extra test python -c 'import sys; print(sys.executable)')" \
  dora run examples/03_workflows/sim_basic_motion/dataflow.sim.yaml --stop-after 8
```

## 9. Real-Robot Workflow & PAOS Forge 2 Skill Commands

```bash
# Build self-contained Linux x86_64 PAOS Node bundle
python3 scripts/build_node_bundle.py --version 2.0.0 --bundle-env --output-dir dist

# Package and run Forge 2 Skill (locks gateway 2.0.3 + robots_hans_e05 2.0.0)
python3 scripts/package_skill.py --source-dir skill-template --output-dir dist
forge skill install dist/hans-e05-arm-2.0.0.tar.gz --local
forge skill start hans-e05-arm --profile hans_e05_real
```

Direct Dora 1.x real workflow template: `examples/03_workflows/real_basic_motion/dataflow.real.yaml`.

## 10. Homomorphic Control and VR Teleoperation Commands

```bash
# Homomorphic control simulation workflow (synthetic master -> safety_clip -> MuJoCo)
DORA_PYTHON="$(uv run --extra test python -c 'import sys; print(sys.executable)')" \
  dora run examples/03_workflows/homomorphic_control/dataflow.sim.yaml --stop-after 5

# VR teleoperation simulation template
DORA_PYTHON="$(uv run --extra test python -c 'import sys; print(sys.executable)')" \
  dora run examples/03_workflows/vr_teleoperation/dataflow.sim.yaml --stop-after 5
```

Real-hardware templates are provided at `examples/03_workflows/homomorphic_control/dataflow.real.yaml` and `examples/03_workflows/vr_teleoperation/dataflow.real.yaml` (both default to `safety.allow_motion=false`).

## 11. VR Parameter Provenance and Calibration

- **MDH & `t_ee`**: Derived from `huayan-robotics/elfin_model @ 84baf18` (`elfin5_l.urdf`), cross-checked against live E05-L Pro HRIF telemetry; documented in [docs/mdh.md](docs/mdh.md) and [config/vr.example.yaml](config/vr.example.yaml).
- **`rotation` & `scale`**: Placeholder defaults in `config/vr.example.yaml` (`enabled: false`); calibrate in MuJoCo simulation before any physical VR teleoperation.

## 12. Safety Notes and Emergency Stop

- Always read [SAFETY.md](SAFETY.md) before enabling `allow_motion: true` or `allow_io: true`.
- Keep the physical hardware E-stop within immediate reach of the operator.
- Software cancel / stop immediately issues HRIF **`GrpStop`**; if the robot cannot be confirmed stopped after timeout or disconnect, the adapter reports terminal `unknown` and blocks further motion until cleared.

## 13. Known Limitations

- **Unmanned motion gate**: Physical `MoveJ` / `MoveL` motion, per-joint real sweep, and live DO actuation have **not** been executed on an unattended robot; they require on-site human-supervised clearance (see [docs/acceptance_report.md](docs/acceptance_report.md)).
- **Single-arm / no-VR site**: Homomorphic master-slave control and physical VR teleoperation are not deployed on the current single-arm test cell (`N/A` in acceptance report).
- **Controller TCP offset**: Live FK comparison against `elfin5_l.urdf` observed a constant `~27.5 mm` flange/TCP offset on the test controller; verify active controller TCP settings before tight Cartesian planning.
- **Release process**: See [RELEASING.md](RELEASING.md) for the standardized `vX.Y.Z (Forge 2.x)` release workflow.
