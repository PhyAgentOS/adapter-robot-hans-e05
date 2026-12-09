# `examples/02_dora_tests` — Forge 2 (Dora 1.x) Single-Node & Topic Tests

Verifies Dora 1.x (`dora-cli 1.0.1`) node startup/shutdown, `forge_msgs.JointState` publishing, `forge_msgs.JointCommand` subscription, camera topic framing, and end-effector DO command routing.

| File | Role |
| --- | --- |
| `dataflow.yaml` | Offline Forge 2 Dora 1.x dataflow (`--mode fake`): tests `JointState` pub/sub, `JointCommand` clipping/ack, and `end_effector_cmd` |
| `dataflow.real.yaml` | Real read-only Forge 2 Dora 1.x dataflow (`--mode real`, `allow_motion: false` in `config/robot.example.yaml`, zero motion) |
| `robot_state_publisher.py` | Dora node wrapper running `hans_e05_nodes.robot_driver_node` |
| `robot_action_subscriber.py` | Dora test harness verifying incoming `JointState` and publishing test `JointCommand` frames |
| `camera_topic_test.py` | Verifies camera Arrow image topic payload formatting |
| `end_effector_test.py` | Verifies end-effector DO JSON command dispatch and status response |

## Run Commands (Dora 1.x / Forge 2)

```bash
# Offline fake-driver Dora 1.x node test (zero hardware required)
DORA_PYTHON="$(uv run python -c 'import sys; print(sys.executable)')" \
  dora run examples/02_dora_tests/dataflow.yaml --stop-after 4

# Real E05-L Pro read-only Dora 1.x state publisher test (zero motion)
DORA_PYTHON="$(uv run python -c 'import sys; print(sys.executable)')" \
  dora run examples/02_dora_tests/dataflow.real.yaml --stop-after 4
```
