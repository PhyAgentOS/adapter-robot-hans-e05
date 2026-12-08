# `assets/urdf`

- `elfin5_l.urdf`: Standalone URDF for the Han's Robot Elfin E05-L Pro (`elfin5_l` EtherCAT variant), with mesh URIs normalized to `../meshes/elfin5_l/`.
- `elfin5_l.urdf.xacro`: Upstream xacro source (`huayan-robotics/elfin_model` @ `84baf18d37eefa46b6f092c7fa1f105f81f70ecb`).

Joint chain: `world -> elfin_base_link -> elfin_base -> elfin_link1..elfin_link6 -> elfin_end_link` (`elfin_joint1..elfin_joint6`).
Checksums are recorded in `../SHA256SUMS`.
