# Validation Log (`adapter-robot-hans-e05` Forge 2)

## 1. Automated CI & Static Checks (Linux x86_64)

- `uv lock --check` & `uv sync --frozen --extra test`: **PASS** (`dora-rs==1.0.1`, `forge-tool==2.1.0`, `forge-msgs==2.2.0`, `forge-common==2.1.0`, `mujoco==4.1.0`).
- `uv build`: **PASS** (`robots_hans_e05-2.0.0-py3-none-any.whl`, `robots_hans_e05-2.0.0.tar.gz`).
- `uv run python -m unittest discover -s tests -v`: **PASS** (offline ToolEndpoint contract, Forge Robot Driver unit tests, asset SHA-256, URDF/MJCF/GLB structure, MuJoCo load & step).
- `uv run python -m unittest discover -s scripts -p test_release_line.py -v`: **PASS** (12/12) + `check_release_line.py --line 2.x --tag v2.0.0 --default-branch main` → `package_kind: python`.
- `(cd assets && sha256sum --check SHA256SUMS)`: **PASS** (13/13).

## 2. MuJoCo Simulation Verification

- Model load: `assets/mjcf/hans_e05_lpro.xml` & `assets/mjcf/scene.xml` (`nq=6, nu=6`, MuJoCo 4.1.0).
- Stability test: 30 s / 15,000 steps sinusoidal actuation — zero NaN/Inf.
- Full-range sweep: `examples/03_workflows/sim_basic_motion/offline_sim_sweep.py --mode full` — 18/18 segments (6 joints × min/max/zero, `max |err| <= 0.095 rad`, zero NaN/Inf, `540` frames / `18.0 s`) rendered to `1280x720@30fps` H.264 MP4 (`mujoco_sim_sweep.mp4`).
- Dora 1.x simulation workflows: `examples/03_workflows/sim_basic_motion/dataflow.sim.yaml` (`1,675` physics steps, `10` waypoints) and `examples/03_workflows/homomorphic_control/dataflow.sim.yaml` (`1,650` physics steps, `9` waypoints through `safety_clip`) ran cleanly under `dora-cli 1.0.1`.

## 3. Real-Robot Read-Only & Forge 2 Verification (Zero Physical Motion)

- SDK read-only test: `examples/01_sdk_tests/read_state.py --samples 3` connected to E05-L Pro HRIF TCP `192.168.10.10:10003` (`model=E05-L_Pro`, `fsm=33`, `enabled=1`, `error=0`, `estop=0`).
- Camera read-only test: `examples/01_sdk_tests/camera_read.py` captured live `1280x720` RGB frame from Orbbec Gemini 2.
- Dora 1.x node tests: `examples/02_dora_tests/dataflow.yaml` (fake, `17` states / `3` commands safely blocked / `5` statuses / camera frames) and `examples/02_dora_tests/dataflow.real.yaml` (real E05-L Pro read-only, `14` live `JointState` frames in rad) passed under `dora-cli 1.0.1`.
- Live PAOS Forge 2 stack: ran published `gateway-2.0.3-linux-x86_64` + `robots_hans_e05-2.0.0-linux-x86_64` + `hans-e05-arm-2.0.0.tar.gz` under `dora-cli 1.0.1`; Gateway lease reached `active`, all 4 tool contexts `ready=true`, live `robot.read_state` succeeded, out-of-bounds `z=-100mm` rejected with `HANS_WORKSPACE_LIMIT_EXCEEDED` (zero motion), and live Orbbec RGB video (`success-forge2.mp4`, 8.48 s) attached to Skill `2.0.0`.
- Physical motion & DO gate: live `MoveJ`/`MoveL`/sweep/DO commands were intentionally withheld pending on-site human-supervised clearance.
