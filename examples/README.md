# `examples/` — Layered Verification Examples

Follows the **Robot Onboarding Handbook (§9)** three-layer structure:

1. `01_sdk_tests/`: Direct HRIF TCP/IP (`port 10003`) hardware tests without Dora (`read_state.py`, `move_single_joint.py`, `gripper_open_close.py`, `camera_read.py`, `safety_stop.py`, `joint_range_sweep.py`).
2. `02_dora_tests/`: Forge 2 (`dora 1.0.1`) node lifecycle and topic pub/sub tests (`robot_state_publisher.py`, `robot_action_subscriber.py`, `camera_topic_test.py`, `end_effector_test.py`, `dataflow.yaml`, `dataflow.real.yaml`).
3. `03_workflows/`: End-to-end workflows covering simulation (`sim_basic_motion/`), real robot (`real_basic_motion/`), homomorphic control (`homomorphic_control/`), and VR teleoperation (`vr_teleoperation/`).

> Every script that can command real physical motion or DO outputs defaults to **dry-run** and requires an explicit `--confirm-real` flag plus on-site E-stop readiness (see `SAFETY.md`).
