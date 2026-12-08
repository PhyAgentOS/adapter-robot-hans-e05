# `examples/01_sdk_tests` — Direct HRIF TCP Minimal Tests (No Dora)

These scripts talk directly to the Han's Robot E05-L Pro controller over HRIF TCP/IP (`192.168.10.10:10003` by default; override with `HANS_E05_IP` / `HANS_E05_PORT`).

| Script | Purpose | Hardware Safety |
| --- | --- | --- |
| `read_state.py` | Connect and read model, FSM, safety flags, 6-axis joints (deg/rad), and TCP pose | Strictly read-only (zero motion) |
| `move_single_joint.py` | Safe single-joint `+delta` and return to start at low speed | Dry-run by default; requires `--confirm-real` |
| `gripper_open_close.py` | Actuate end-flange (`SetEndDO`) or box (`SetBoxDO`) digital output (e.g. pneumatic suction) | Dry-run by default; requires `--confirm-real` |
| `camera_read.py` | Verify Orbbec RGB camera capture link (`pyorbbecsdk`) | Strictly read-only |
| `safety_stop.py` | Issue immediate controller stop (`GrpStop`) and confirm stopped status | Dry-run by default; requires `--confirm-real` |
| `joint_range_sweep.py` | Safe low-speed min → max → home sweep across joints | Dry-run by default; requires `--confirm-real` |

## Example Commands

```bash
# Pure read-only hardware check (zero motion)
uv run python examples/01_sdk_tests/read_state.py --samples 3

# Dry-run single-joint plan (no motion sent)
uv run python examples/01_sdk_tests/move_single_joint.py --joint 1 --delta-deg 1.0

# Supervised real hardware single-joint test (operator at E-stop)
uv run python examples/01_sdk_tests/move_single_joint.py --joint 1 --delta-deg 1.0 --vel 5 --confirm-real
```
