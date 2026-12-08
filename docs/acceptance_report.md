# Han's Robot Elfin E05-L Pro — Acceptance Report (`Robots接入验收`)

Reference standards: **Robot Onboarding Handbook (`Robot接入手册 §12`)** & **Robots Acceptance Spec (`Robots接入验收`)**.
Target stack: **PAOS Forge 2** (`dora-rs==1.0.1`, `forge-tool==2.1.0`, `forge-msgs==2.2.0`, `forge-common==2.1.0`, `gateway 2.0.3`, `mujoco 4.1.0`).

Legend: `[✓]` Passed & verified · `[○]` Pending / manual safety gate (reason explained) · `[-]` Not applicable to current workcell.

## 15-Item Acceptance Checklist

| # | Acceptance Item | Status | Evidence / Reason |
| --- | --- | --- | --- |
| 1 | 厂商资料和资产文件已归档 | `[✓]` | `assets/urdf/elfin5_l.urdf(.xacro)`, 8 STL meshes in `assets/meshes/elfin5_l/`, `assets/mjcf/{hans_e05_lpro,scene}.xml`, `assets/glb/hans_e05_lpro.glb`, `assets/SHA256SUMS` (13/13 verified), `THIRD_PARTY_NOTICES.md`. |
| 2 | joint 数量、名称、顺序、单位、限位、零位、正方向已记录 | `[✓]` | `docs/joint_table.md`, `config/robot.example.yaml`, `README.md` §3 / `README_zh.md` §3 (`joint1..joint6`, rad/deg, limits, zero, directions). |
| 3 | SDK 最小测试可读取状态 | `[✓]` | `examples/01_sdk_tests/read_state.py` executed live against E05-L Pro HRIF `192.168.10.10:10003` (`model=E05-L_Pro`, `fsm=33`, 6-axis joints & TCP pose); `camera_read.py` verified Orbbec Gemini 2 (`1280x720`). |
| 4 | SDK 最小测试可安全下发单关节动作 | `[○]` | `examples/01_sdk_tests/move_single_joint.py` implemented (dry-run default, `--confirm-real` gate, speed & ±10° caps); **not executed on live arm** to enforce zero unmanned physical motion — requires on-site operator with E-stop. |
| 5 | 末端执行器可控制 | `[○]` | `io.set_do` (`SetEndDO`/`SetBoxDO`), `HansForgeRobotDriver.set_end_effector`, and `examples/01_sdk_tests/gripper_open_close.py` verified via offline fake-driver tests; **live DO actuation not triggered** without on-site physical inspection. |
| 6 | 仿真模型可加载，joint 顺序和运动方向正确 | `[✓]` | MuJoCo 4.1 loads `assets/mjcf/hans_e05_lpro.xml` & `assets/mjcf/scene.xml` (`nq=6, nu=6`); `tests/test_assets.py` verifies joint names/order, URDF/MJCF mesh integrity, GLB header, and 30 s / 15,000-step stability (zero NaN/Inf). |
| 7 | 仿真中所有 joint 可完成最小角度、最大角度、归零测试 | `[✓]` | `examples/03_workflows/sim_basic_motion/offline_sim_sweep.py --mode full` completed all 18 segments (6 joints × min/max/zero) cleanly in MuJoCo 4.1 with rendered H.264 video (`mujoco_sim_sweep.mp4`). |
| 8 | 真机中所有 joint 可完成安全范围内的最小角度、最大角度、归零测试 | `[○]` | `examples/01_sdk_tests/joint_range_sweep.py` ready (`±5°` low-speed safe default + `--confirm-real`); **not executed on live arm** pending on-site human-supervised cell clearance. |
| 9 | Forge robot driver 可稳定读取状态并下发动作 | `[✓]` | Both standard Forge 2 Robot Driver (`robot_driver_node.py`: `JointState`/`JointCommand` rad, clipping, `GrpStop`) and Forge 2 Gateway ToolEndpoint (`main.py`: `robot.hans_e05`) verified via unit tests, live read-only HRIF telemetry, and live workspace safety rejection (`HANS_WORKSPACE_LIMIT_EXCEEDED`). |
| 10 | Dora 节点测试通过 | `[✓]` | `examples/02_dora_tests/dataflow.yaml` (fake driver, `JointState`/`JointCommand`/DO/camera topics) and `dataflow.real.yaml` (real E05-L Pro read-only state publisher) both passed under **Dora 1.0.1** (`dora-cli 1.0.1`). |
| 11 | 仿真 workflow 和真机 workflow 均可运行 | `[✓]` | `examples/03_workflows/sim_basic_motion/dataflow.sim.yaml` passed under Dora 1.0.1 + MuJoCo 4.1; `real_basic_motion` / `hans-e05-arm 2.0.0` passed live under Dora 1.0.1 + published `gateway 2.0.3` + `robots_hans_e05 2.0.0` with live Orbbec read-only video (`success-forge2.mp4`). |
| 12 | 同构控制在仿真和真机中姿态一致 | `[-]` | Not applicable (`single-arm workcell`, no master-follower arm pair); simulation workflow `examples/03_workflows/homomorphic_control/dataflow.sim.yaml` + `safety_clip.py` verified under Dora 1.0.1, real template provided. |
| 13 | VR 遥操在仿真和真机中方向、缩放、末端姿态符合预期 | `[-]` | Not applicable (no VR headset deployed on site); `config/vr.example.yaml` (`enabled: false`) and `examples/03_workflows/vr_teleoperation/` simulation & real templates provided. |
| 14 | MDH、rotation、scale、t_ee 已记录来源、标定方法和验证结果 | `[✓]` | Documented in `docs/mdh.md` and `config/vr.example.yaml` (MDH & `t_ee=0.1565 m` from `elfin_model @ 84baf18` + live E05-L Pro FK cross-check; `rotation`/`scale` explicitly recorded as N/A placeholders pending VR setup). |
| 15 | 所有资产、代码、配置、参数和示例均已提交并记录使用方式 | `[✓]` | Full repository committed to PR #1 (`PhyAgentOS/adapter-robot-hans-e05`), 13-section `README.md` & `README_zh.md`, CI/release workflows (`vX.Y.Z (Forge 2.x)`), `uv.lock`, and published Forge 2 Node `2.0.0` + Skill `2.0.0` on PAOS Resource Platform. |

## Summary

- Passed: **10 / 15** (`[✓]`)
- Pending on-site human-supervised motion/IO gate: **3 / 15** (`[○]` — items #4, #5, #8; strictly zero unmanned physical actuation)
- Not applicable on current single-arm non-VR workcell: **2 / 15** (`[-]` — items #12, #13; simulation templates verified)
- Automated verification script: `uv run --extra test python scripts/run_acceptance_check.py`
