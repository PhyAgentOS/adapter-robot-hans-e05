# Changelog

## 2.0.0 (2026-12-09)

- **BREAKING**: Migrate adapter node (`robots_hans_e05`) and Skill template (`hans-e05-arm`) from Forge 1.x (`dora-rs==0.4.1`) to **PAOS Forge 2** (`dora-rs==1.0.1`, `forge-tool[dora]==2.1.0`, `forge-msgs==2.2.0`, `forge-common==2.1.0`).
- Add E05-L Pro (`elfin5_l`) robot model assets under `assets/` (URDF, xacro, 8 STL meshes, MuJoCo `hans_e05_lpro.xml` + `scene.xml` with `implicitfast` + adjacent-link contact exclusions + armature/PD tuning, visualization `hans_e05_lpro.glb`, and `SHA256SUMS`) along with `docs/{joint_table.md,mdh.md,validation.md,acceptance_report.md}` and automated asset/MuJoCo tests (`tests/test_assets.py`).
- Align full repository structure with the PAOS Robot Onboarding Handbook (`Robot接入手册` & `Robots接入验收`):
  - Add `config/{robot.example.yaml,vr.example.yaml,calibration/README.md}`.
  - Add standard Forge 2 Robot Driver (`src/hans_e05_nodes/robot_driver_node.py` + `tests/test_robot_driver_node.py`, `forge-msgs 2.2.0` `JointState`/`JointCommand` in radians, safety clipping, `GrpStop`, and DO support) alongside the Gateway `ToolEndpoint` (`main.py`).
  - Add 3-layer runnable `examples/` (`01_sdk_tests/`, `02_dora_tests/`, `03_workflows/{sim_basic_motion,real_basic_motion,homomorphic_control,vr_teleoperation}/`), 13-section `README.md` / `README_zh.md`, and `scripts/run_acceptance_check.py`.
- Add standardized PhyAgentOS CI & release tooling (`.github/workflows/{ci.yml,release-checks.yml,release.yml,build-linux-x86_64.yml}`, `scripts/{check_release_line.py,test_release_line.py}`, `RELEASING.md`, `CONTRIBUTING.md`, `NOTICE`, `SECURITY.md`, `uv.lock`) aligned with `vX.Y.Z (Forge 2.x)` release naming.
- Lock Skill template (`hans-e05-arm 2.0.0`, `forge_version: "2"`) against published Forge 2 `gateway-2.0.3-linux-x86_64` and `robots_hans_e05-2.0.0-linux-x86_64`.
- Migrate `dataflow.yaml` to native Dora 1.x queues (`queue_size: 1000`, removing Forge 1 `_unstable_debug` workaround) and `gateway.yaml` `lease_ttl_ms: 10000`.
- Relax Arrow carrier check in `main.py` to support Dora 1.x `ToolMessage.from_arrow()` directly.

## 0.1.1 (2026-12-08)

- Fix PAOS Core v1.0.0 `ArchiveValidator` compatibility in `directory_tar_gz` Node bundle: install Python runtime dependencies directly into bundled standalone CPython `site-packages`, eliminating `venv/bin/python* -> ../../python/...` parent-traversal symlinks.
- Add strict zero-`..` symlink check to `scripts/build_node_bundle.py` archive validator and resolve symlinks in `launcher.sh` for `${FORGE_RUNTIME_BIN}` dispatch.

## 0.1.0 (2026-12-08)

- Initial Forge 1.x / Dora 0.4.1 ToolEndpoint adapter (`robots_hans_e05`) for Han's Robot Elfin E05-L Pro over pure-Python HRIF TCP/IP (port 10003), with zero proprietary SDK dependencies.
- Exposes four Gateway-governed tools under endpoint `robot.hans_e05`:
  - `robot.read_state` (Query): model, FSM, safety flags, 6-axis joint angles (deg/rad), and Base-frame TCP pose (extrinsic XYZ Euler).
  - `motion.move_joints` (Action, cancellable via `GrpStop`): joint-space `MoveJ` with joint/speed caps and hardware preflight checks.
  - `motion.move_pose` (Action, cancellable via `GrpStop`): Cartesian linear `MoveL` with workspace box, reach radius, and linear speed caps.
  - `io.set_do` (Action): `SetEndDO` / `SetBoxDO` digital output control with bit allowlists.
- Added relocatable Linux x86_64 `directory_tar_gz` Node builder (`scripts/build_node_bundle.py`), flat Skill packager (`scripts/package_skill.py`), `skill-template/` (`hans-e05-arm`), and offline unit/contract tests (`tests/test_hans_e05_node.py`).
