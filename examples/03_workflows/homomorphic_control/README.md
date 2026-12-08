# `homomorphic_control` — Master-Follower Joint-Space Teleoperation

Provides Forge 2 Dora 1.x templates (`dataflow.sim.yaml`, `dataflow.real.yaml`) and a `safety_clip.py` joint-limit + step-rate limiter for homomorphic master-to-follower control.

> **Site Status**: `N/A` (`-`) — the current test workcell has a single E05-L Pro arm (no master-follower pair). Always validate in `dataflow.sim.yaml` first before connecting a physical master arm.

## Simulation Check

```bash
DORA_PYTHON="$(uv run --extra test python -c 'import sys; print(sys.executable)')" \
  dora run examples/03_workflows/homomorphic_control/dataflow.sim.yaml --stop-after 5
```
