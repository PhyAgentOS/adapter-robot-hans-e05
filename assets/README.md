# Robot Model Assets (`assets/`)

This directory delivers the kinematic, simulation, and visualization model assets for the **Han's Robot (Huayan Robotics) Elfin E05-L Pro** (`elfin5_l`, 6-axis industrial arm).

## Directory Layout

| Path | Role | Notes |
| --- | --- | --- |
| `urdf/elfin5_l.urdf` | Canonical URDF model | Derived from upstream `elfin5_l.urdf.xacro` (EtherCAT variant) with relative mesh paths `../meshes/elfin5_l/` |
| `urdf/elfin5_l.urdf.xacro` | Upstream ROS xacro source | Reference xacro from `huayan-robotics/elfin_model` |
| `meshes/elfin5_l/*.STL` | Link geometry meshes | 8 STL meshes (`elfin_base.STL`, `elfin_link1..6.STL`, `elfin_end_link.STL`) |
| `mjcf/hans_e05_lpro.xml` | MuJoCo robot model | 6 revolute joints (`joint1..joint6`) + 6 position actuators (`timestep=0.002`) |
| `mjcf/scene.xml` | MuJoCo simulation scene | Complete runnable scene (robot + floor + key light + `overview` camera) |
| `glb/hans_e05_lpro.glb` | Self-contained Web/Viewer GLB | glTF 2.0 binary exported from MJCF for web/3D visualization |
| `SHA256SUMS` | Integrity manifest | SHA-256 digests for every committed asset file |

## Provenance & Verification

- **Upstream source**: `https://github.com/huayan-robotics/elfin_model` @ commit `84baf18d37eefa46b6f092c7fa1f105f81f70ecb` (`urdf/ROS1/ethercat/elfin5_l.urdf.xacro` and `model/ethercat/elfin5_l/*.STL`).
- **Integrity check**:
  ```bash
  (cd assets && sha256sum --check SHA256SUMS)
  ```
- **MuJoCo load check**:
  ```bash
  uv run --extra test python -c "import mujoco; m = mujoco.MjModel.from_xml_path('assets/mjcf/scene.xml'); print(m.nq, m.nu)"
  ```
- See `docs/joint_table.md`, `docs/mdh.md`, and `THIRD_PARTY_NOTICES.md` for kinematic parameters, real-robot FK comparison, and third-party notices.
