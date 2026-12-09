# adapter-robot-hans-e05

[English](README.md)

面向 **大族 / 华沿机器人 Elfin E05-L Pro** 六轴工业机械臂的 PhyAgentOS **Forge 2 / Dora 1.x**（`dora-rs==1.0.1`、`forge-tool==2.1.0`、`forge-msgs==2.2.0`、`forge-common==2.1.0`）完整接入仓库，包含运动学/仿真模型资产、标准 Forge Robot Driver、PAOS Gateway ToolEndpoint 节点与 `hans-e05-arm 2.0.0` Skill 模板。

---

## 1. 机器人型号和构型说明

- **型号**：大族 / 华沿机器人 **Elfin E05-L Pro**（`elfin5_l`，6 轴串联工业机械臂，标称臂展 950 mm，负载 5 kg）。
- **通信协议**：控制器原生 HRIF ASCII TCP/IP 协议（默认 `192.168.10.10:10003`，可通过环境变量 `HANS_E05_IP` / `HANS_E05_PORT` 覆盖）。
- **提供的 Forge 2 节点**：
  - `hans_e05_nodes.main`（`robots_hans_e05`）：PAOS Forge 2 **ToolEndpoint**（`robot.hans_e05`），通过 Forge Gateway `2.0.3` 暴露 `robot.read_state`、`motion.move_joints`、`motion.move_pose`、`io.set_do`。
  - `hans_e05_nodes.robot_driver_node`：符合《Robot接入手册 §8》的标准 Forge 2 **Robot Driver**，统一弧度制收发 `forge_msgs.JointState` / `forge_msgs.JointCommand`、急停 `emergency_stop` 与末端 `end_effector_cmd`。

## 2. 资产文件说明（`assets/`）

- `assets/urdf/elfin5_l.urdf`、`assets/urdf/elfin5_l.urdf.xacro`：官方 URDF/xacro（来源 `huayan-robotics/elfin_model @ 84baf18`，mesh 路径已归一化为 `../meshes/elfin5_l/`）。
- `assets/meshes/elfin5_l/*.STL`：8 个连杆 STL 网格文件。
- `assets/mjcf/hans_e05_lpro.xml`、`assets/mjcf/scene.xml`：MuJoCo 6 关节仿真模型与完整场景（2 ms 步长、6 个 position actuator、含地面/光源/`overview` 相机）。
- `assets/glb/hans_e05_lpro.glb`：自包含 glTF 2.0 可视化模型。
- `assets/SHA256SUMS`：全量资产校验清单，可通过 `(cd assets && sha256sum --check SHA256SUMS)` 复验。

## 3. Joint 名称、顺序、单位、范围、零位和正方向

统一 `actuator_order`：`["joint1", "joint2", "joint3", "joint4", "joint5", "joint6"]`（URDF 中为 `elfin_joint1..elfin_joint6`）。
标准 Forge Robot Driver 与 MuJoCo 统一使用 **弧度（rad）**；HRIF 底层使用 **角度（deg）**（`robot.read_state` 同时返回 `joints_deg` 与 `joints_rad`）。

| 序号 | 名称 | URDF / MJCF 限位（rad） | 适配节点默认软限位（deg） | 零位与正方向 |
| --- | --- | --- | --- | --- |
| 1 | `joint1` | `[-3.14, +3.14]` | `[-355, +355]` | 控制器零位 `0°`；基座 +Z 逆时针 |
| 2 | `joint2` | `[-2.35, +2.35]` | `[-135, +135]` | 控制器零位 `0°`；肩关节俯仰 |
| 3 | `joint3` | `[-2.61, +2.61]` | `[-153, +153]` | 控制器零位 `0°`；肘关节俯仰 |
| 4 | `joint4` | `[-3.14, +3.14]` | `[-355, +355]` | 控制器零位 `0°`；前臂旋转 |
| 5 | `joint5` | `[-2.56, +2.56]` | `[-180, +180]` | 控制器零位 `0°`；腕部俯仰 |
| 6 | `joint6` | `[-3.14, +3.14]` | `[-355, +355]` | 控制器零位 `0°`；法兰旋转 |

详细关节表与 Base 系外旋 XYZ 欧拉角（`R = Rz @ Ry @ Rx`）说明见 [docs/joint_table.md](docs/joint_table.md)。

## 4. 末端执行器说明

- 通过 `io.set_do` 与 `end_effector_cmd` 控制末端法兰数字输出（`target="end"` → `SetEndDO`，默认位号白名单 `[0, 1, 2, 3]`）或电箱数字输出（`target="box"` → `SetBoxDO`，位号 `[0..7]`），适用于气动吸盘电磁阀等末端。
- URDF 标称法兰外参 `t_ee = [0.0, 0.0, 0.1565] m`（`elfin_link6 -> elfin_end_link`），现场需核对控制器当前生效 TCP 偏置（见 [docs/mdh.md](docs/mdh.md)）。

## 5. SDK 安装和连接方式

零闭源 SDK 依赖：纯 Python 标准库 TCP Socket 直连控制器 HRIF `10003` 端口。

```bash
uv sync --frozen --extra test
uv run python -m unittest discover -s tests -v
uv run python -m unittest discover -s scripts -p test_release_line.py -v
```

通过 `config/robot.example.yaml`、`skill-template/profiles/hans_e05_real/hans_e05.yaml` 或环境变量 `HANS_E05_IP` / `HANS_E05_PORT` 指定控制器地址。

## 6. SDK 最小测试命令（`examples/01_sdk_tests/`）

```bash
# 纯只读状态读取（零物理动作）
uv run python examples/01_sdk_tests/read_state.py --samples 3

# 现场 Orbbec 相机链路检测（纯只读）
python examples/01_sdk_tests/camera_read.py

# 单关节低速测试（默认干跑不动真机；现场有急停监护时显式加 --confirm-real）
uv run python examples/01_sdk_tests/move_single_joint.py --joint 1 --delta-deg 1.0 --vel 5

# 末端 DO 与 GrpStop 急停测试（默认干跑）
uv run python examples/01_sdk_tests/gripper_open_close.py --target end --bit 0
uv run python examples/01_sdk_tests/safety_stop.py
```

## 7. Dora 节点测试命令（`examples/02_dora_tests/`）

```bash
# 离线 Forge 2 (dora 1.0.1) 假驱动状态/动作/末端/相机话题全链路测试
DORA_PYTHON="$(uv run python -c 'import sys; print(sys.executable)')" \
  dora run examples/02_dora_tests/dataflow.yaml --stop-after 4

# 真机 E05-L Pro 只读 Dora 1.x 状态发布测试（allow_motion=false，零运动）
DORA_PYTHON="$(uv run python -c 'import sys; print(sys.executable)')" \
  dora run examples/02_dora_tests/dataflow.real.yaml --stop-after 4
```

## 8. 仿真 Workflow 启动命令（`examples/03_workflows/sim_basic_motion/`）

```bash
# MuJoCo 全 6 轴最小角 -> 最大角 -> 归零测试并渲染 H.264 仿真视频
MUJOCO_GL=osmesa uv run --extra test python examples/03_workflows/sim_basic_motion/offline_sim_sweep.py \
  --mode full --output-jsonl validation_output/sim_sweep_full.jsonl \
  --video validation_output/mujoco_sim_sweep.mp4

# Dora 1.x MuJoCo 仿真数据流
DORA_PYTHON="$(uv run --extra test python -c 'import sys; print(sys.executable)')" \
  dora run examples/03_workflows/sim_basic_motion/dataflow.sim.yaml --stop-after 8
```

## 9. 真机 Workflow 与 PAOS Forge 2 Skill 启动命令

```bash
# 构建 Linux x86_64 自包含 Node 包
python3 scripts/build_node_bundle.py --version 2.0.0 --bundle-env --output-dir dist

# 打包并运行 Forge 2 Skill（锁定 gateway 2.0.3 + robots_hans_e05 2.0.0）
python3 scripts/package_skill.py --source-dir skill-template --output-dir dist
forge skill install dist/hans-e05-arm-2.0.0.tar.gz --local
forge skill start hans-e05-arm --profile hans_e05_real
```

直接运行的 Dora 1.x 真机数据流位于 `examples/03_workflows/real_basic_motion/dataflow.real.yaml`。

## 10. 同构控制和 VR 遥操启动命令

```bash
# 同构控制仿真数据流（主臂信号 -> safety_clip -> MuJoCo 从臂）
DORA_PYTHON="$(uv run --extra test python -c 'import sys; print(sys.executable)')" \
  dora run examples/03_workflows/homomorphic_control/dataflow.sim.yaml --stop-after 5

# VR 遥操仿真模板数据流
DORA_PYTHON="$(uv run --extra test python -c 'import sys; print(sys.executable)')" \
  dora run examples/03_workflows/vr_teleoperation/dataflow.sim.yaml --stop-after 5
```

对应真机模板位于 `examples/03_workflows/homomorphic_control/dataflow.real.yaml` 与 `examples/03_workflows/vr_teleoperation/dataflow.real.yaml`（默认 `allow_motion=false`）。

## 11. VR 参数来源和标定方法

- **MDH 与 `t_ee`**：源自 `huayan-robotics/elfin_model @ 84baf18`（`elfin5_l.urdf`），并已与真机 E05-L Pro 实时 HRIF 位姿做 FK 对照验证，详见 [docs/mdh.md](docs/mdh.md) 与 [config/vr.example.yaml](config/vr.example.yaml)。
- **`rotation` 与 `scale`**：当前单臂工位未部署 VR 设备，`config/vr.example.yaml` 保留安全占位模板（`enabled: false`）；启用前须先在 MuJoCo 仿真中标定方向与缩放比例。

## 12. 安全注意事项和急停方式

- 启用真实运动前务必阅读 [SAFETY.md](SAFETY.md) 并清场，操作员须始终手握实体急停拍钮。
- 软件取消或急停触发时节点会立即向控制器下发 HRIF **`GrpStop`**；如遇通信超时/失联无法确认物理停止，节点按 PAOS 契约返回终态 `unknown` 并阻断后续运动。

## 13. 已知限制

- **真机物理运动人工门禁**：为确保无人值守工位安全，本次真机验证严格限定为只读遥测与越界拦截（零物理运动）；单关节真机动作、全关节真机扫掠与真实 DO 触发需现场人工监护后完成验收（详见 [docs/acceptance_report.md](docs/acceptance_report.md)）。
- **单臂/无 VR 工位**：同构主从控制与真机 VR 遥操因现场仅有单台机械臂且无 VR 设备，验收表中标注 `[-]`（不适用），已提供完整仿真流与配置模板。
- **控制器 TCP 偏置**：实机 FK 对照显示测试控制器存在约 `27.5 mm` 恒定法兰/TCP 偏置，高精度笛卡尔规划前须以示教器/CPS 当前 TCP 参数为准。
- **发布流程**：标准 `vX.Y.Z (Forge 2.x)` Release 流程见 [RELEASING.md](RELEASING.md)。
