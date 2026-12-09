# `examples/03_workflows` — End-to-End Workflows

Follows the **Robot Onboarding Handbook (§9.3 & §10)** four-workflow structure:

| Directory | Description | Status |
| --- | --- | --- |
| `sim_basic_motion/` | MuJoCo simulation workflow (`assets/mjcf/scene.xml`) with all-6-joint min → max → zero sweep & MP4 video export | Verified (Dora 1.0.1 + MuJoCo 4.1) |
| `real_basic_motion/` | Real E05-L Pro Forge 2 workflow (`gateway 2.0.3` + `robots_hans_e05 2.0.0`) | Verified (read-only telemetry + workspace guard; physical motion requires on-site E-stop supervision) |
| `homomorphic_control/` | Master-follower joint-space teleop templates (`dataflow.sim.yaml`, `dataflow.real.yaml`, `safety_clip.py`) | Templates ready (`N/A` on site: single arm only) |
| `vr_teleoperation/` | VR Cartesian teleop templates (`dataflow.sim.yaml`, `dataflow.real.yaml`, `config/vr.example.yaml`) | Templates ready (`N/A` on site: no VR headset deployed) |
