# `assets/mjcf`

MuJoCo simulation assets derived from `../urdf/elfin5_l.urdf`:

- `hans_e05_lpro.xml`: 6-DoF arm model (`joint1..joint6`) with 6 position actuators (`act_joint1..act_joint6`, `timestep=0.002`, `gravity="0 0 -9.81"`).
- `scene.xml`: Standalone simulation scene adding a ground plane (`floor`), key light (`key`), and fixed camera (`overview`).

## Quick Load Check

```bash
uv run --extra test python -c "import mujoco; m = mujoco.MjModel.from_xml_path('assets/mjcf/scene.xml'); print(f'nq={m.nq}, nu={m.nu}')"
```

Mesh files are referenced relatively at `../meshes/elfin5_l/*.STL`.
