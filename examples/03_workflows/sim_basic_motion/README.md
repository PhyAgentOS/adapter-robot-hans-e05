# `sim_basic_motion` — MuJoCo Simulation Workflow (All-Joint Min / Max / Zero)

Exercises all 6 revolute joints (`joint1..joint6`) of `assets/mjcf/scene.xml` through their minimum limit, maximum limit, and zero return.

## 1. Standalone Sweep + Video Rendering

```bash
MUJOCO_GL=osmesa uv run --extra test python examples/03_workflows/sim_basic_motion/offline_sim_sweep.py \
  --mode full --output-jsonl validation_output/sim_sweep_full.jsonl \
  --video validation_output/mujoco_sim_sweep.mp4
```

(On hosts with headless EGL support, `MUJOCO_GL=egl` also works.)

## 2. Forge 2 (Dora 1.x) Simulation Dataflow

```bash
DORA_PYTHON="$(uv run --extra test python -c 'import sys; print(sys.executable)')" \
  dora run examples/03_workflows/sim_basic_motion/dataflow.sim.yaml --stop-after 8
```
