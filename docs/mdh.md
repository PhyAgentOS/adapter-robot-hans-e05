# Han's Robot Elfin E05-L Pro — Kinematics & Modified DH Parameters

## 1. Kinematic Source

- **Upstream model**: `https://github.com/huayan-robotics/elfin_model` @ commit `84baf18d37eefa46b6f092c7fa1f105f81f70ecb` (`urdf/ROS1/ethercat/elfin5_l.urdf.xacro`)
- **Repository URDF**: `assets/urdf/elfin5_l.urdf`
- **Repository MJCF**: `assets/mjcf/hans_e05_lpro.xml` and `assets/mjcf/scene.xml`

### Key Link Dimensions (from `elfin5_l.urdf`)

| Feature | Value |
| --- | --- |
| Base to `elfin_joint1` (`z`) | `0.2200 m` |
| Upper arm (`elfin_link2 -> elfin_link3`, `y`) | `0.4550 m` |
| Forearm (`elfin_link4 -> elfin_link5`, `z`) | `0.4950 m` |
| Wrist to flange (`elfin_link6 -> elfin_end_link`, `z`) | `0.1565 m` |

## 2. Modified DH Parameters (Craig Convention)

Each joint transform follows Craig's Modified DH convention:

```text
T_i = Rx(alpha_{i-1}) @ Tx(a_{i-1}) @ Rz(theta_i + theta_offset_i) @ Tz(d_i)
```

| Joint | `a_{i-1}` (m) | `alpha_{i-1}` (rad) | `d_i` (m) | `theta_offset_i` (rad) |
| --- | --- | --- | --- | --- |
| 1 | `0.000000` | `0.000000` | `0.220000` | `0.000000` |
| 2 | `0.000000` | `+1.570800` | `-0.284529` | `+1.570792` |
| 3 | `0.455000` | `+3.141585` | `-0.284529` | `-1.570801` |
| 4 | `0.000000` | `-1.570800` | `0.495000` | `+3.141593` |
| 5 | `0.000000` | `-1.570800` | `0.000000` | `-3.141593` |
| 6 | `0.000000` | `-1.570800` | `0.156500` | `-3.141593` |

## 3. Forward Kinematics Cross-Check Against Live E05-L Pro

Cross-checked `assets/urdf/elfin5_l.urdf` FK (to `elfin_end_link`) against live read-only HRIF `ReadActPos` telemetry from an E05-L Pro workcell:

| Sample | Live `joints_deg` | URDF Flange FK (mm) | Live Controller TCP (mm) | Norm Offset (mm) |
| --- | --- | --- | --- | --- |
| Pose A | `[61.716, -22.119, 122.936, -141.464, -10.499, 317.685]` | `[232.99, 470.48, 96.85]` | `[236.02, 482.71, 72.39]` | `27.51` |
| Pose B | `[44.964, -22.762, 120.487, 180.041, -62.675, 284.836]` | `[285.64, 285.42, 102.20]` | `[277.07, 276.89, 77.41]` | `27.58` |

Both independent poses exhibit a constant `~27.5 mm` norm difference consistent with the active flange/tool TCP offset configured on the test controller (`t_ee` in URDF is `0.1565 m` to `elfin_end_link`; verify the active controller TCP definition via the Han's teach pendant / CPS before using URDF FK for tight Cartesian planning).

## 4. Teleoperation Parameter Summary (`MDH`, `rotation`, `scale`, `t_ee`)

| Parameter | Value / Status | Provenance & Calibration Method | Verification |
| --- | --- | --- | --- |
| `MDH` | 6-joint Craig table above (`config/vr.example.yaml`) | Fitted from `huayan-robotics/elfin_model @ 84baf18` (`elfin5_l.urdf`) | Cross-checked against URDF FK & live E05-L Pro HRIF poses |
| `t_ee` | `[0.0, 0.0, 0.1565] m`, `rpy=[0, 0, 0]` | `elfin_link6 -> elfin_end_link` transform in `elfin5_l.urdf` | Constant `~27.5 mm` controller TCP offset noted above |
| `rotation` | Identity placeholder (`3x3`), `enabled: false` | VR headset not deployed on current single-arm cell | Pending simulation & on-site VR calibration (`N/A`) |
| `scale` | `[0.5, 0.5, 0.5]`, `enabled: false` | Conservative placeholder in `config/vr.example.yaml` | Pending simulation & on-site VR calibration (`N/A`) |
