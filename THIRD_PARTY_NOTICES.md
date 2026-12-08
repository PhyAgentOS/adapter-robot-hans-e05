# Third-Party Notices

This repository (`adapter-robot-hans-e05`) is licensed under the Apache License, Version 2.0 (`LICENSE`).

## Robot Model Assets

- **`assets/urdf/elfin5_l.urdf`, `assets/urdf/elfin5_l.urdf.xacro`, `assets/meshes/elfin5_l/*.STL`**
  - Upstream source: `https://github.com/huayan-robotics/elfin_model` @ commit `84baf18d37eefa46b6f092c7fa1f105f81f70ecb` (Han's Robot / Huayan Robotics Elfin model repository; related ROS package `https://github.com/huayan-robotics/elfin_robot` is published under BSD-3-Clause).
  - Integrity checksums are tracked in `assets/SHA256SUMS`.
  - Note: `huayan-robotics/elfin_model` does not carry an explicit top-level `LICENSE` file; review manufacturer redistribution terms if redistributing downstream commercial derivatives.
- **`assets/mjcf/hans_e05_lpro.xml`, `assets/mjcf/scene.xml`, `assets/glb/hans_e05_lpro.glb`**
  - Derived from `assets/urdf/elfin5_l.urdf` for MuJoCo simulation and Web/3D visualization.

## Runtime & Build Dependencies

This project does **not** vendor or redistribute any proprietary Han's Robot / Huayan Robotics binary SDK. It communicates directly over standard TCP sockets using the documented HRIF ASCII command protocol on port `10003`.

Runtime and development dependencies declared in `pyproject.toml` and `nodes/robots_hans_e05/pyproject.toml` are installed from public registries under their respective open-source licenses:

- `dora-rs` (Apache-2.0)
- `forge-tool`, `forge-msgs`, `forge-common` (Apache-2.0, PhyAgentOS)
- `numpy` (BSD-3-Clause)
- `pyarrow` (Apache-2.0)
- `pydantic` (MIT)
- `PyYAML` (MIT)
- `mujoco` (Apache-2.0, optional simulation/test dependency)
- Standalone CPython 3.12 bundled by `scripts/build_node_bundle.py --bundle-env` via `uv` (`python-build-standalone`, PSF-2.0)
