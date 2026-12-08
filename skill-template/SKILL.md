# hans-e05-arm — 大族 Elfin E05-L Pro 工业机械臂 PAOS 技能

本 Skill 将大族/华沿机器人 **Elfin E05-L Pro**（控制器 HRIF TCP `192.168.10.10:10003`）通过 PhyAgentOS **Forge 2**（Dora 1.x）Registry 托管节点（`gateway 2.0.3` + `robots_hans_e05 2.0.0`）统一接入 PAOS Gateway (`http://127.0.0.1:19004`)。

## 可用工具

1. **`robot.read_state`**（Query，纯只读，零物理动作）
   - HTTP 路径：`POST /tools/robot.hans_e05/read_state:invoke`
   - 读取机械臂型号、FSM 状态、`ready_for_motion`、使能/报错/急停/安全光幕/运动中标志、6 轴关节角（`joints_deg` / `joints_rad`）及 Base 系 TCP 位姿（`tcp_mm_deg` / `tcp_pose_m_deg`）。
2. **`motion.move_joints`**（Action，可取消 `GrpStop`）
   - HTTP 路径：`POST /tools/motion.move_joints:invoke`
   - 执行控制器原生关节空间运动 `MoveJ`，入参为 6 轴目标角 `joints_deg`（度），可选 `vel_percent`（默认 15，上限 30）与 `acc_percent`（默认 30，上限 60）。
3. **`motion.move_pose`**（Action，可取消 `GrpStop`）
   - HTTP 路径：`POST /tools/motion.move_pose:invoke`
   - 执行控制器原生笛卡尔直线运动 `MoveL`，入参为 Base 系位姿 `pose_mm_deg = [X_mm, Y_mm, Z_mm, Rx_deg, Ry_deg, Rz_deg]`（大族官方外旋 XYZ 欧拉角：`R = Rz @ Ry @ Rx`），可选 `vel_mm_s`（默认 50，上限 150）与 `acc_mm_s2`（默认 100，上限 300）。
   - 执行前强制校验工作空间软限位盒（默认 `x/y ∈ [-900, 900] mm`, `z ∈ [50, 1100] mm`, 水平半径 `≤ 920 mm`）。
4. **`io.set_do`**（Action）
   - HTTP 路径：`POST /tools/io.set_do:invoke`
   - 控制末端数字输出（`target: "end"` → `SetEndDO`）或电箱数字输出（`target: "box"` → `SetBoxDO`），如气动吸盘电磁阀。

## 强制操作纪律（真机安全）

1. **先读状态，再下动作**：任何运动任务前必须先调用 `robot.read_state`，确认 `ready_for_motion == true`、`enabled == true`、`error == false`、`estop == false`、`safety_guard == false`。
2. **相对微调先算再发**：若需"向上抬升 20mm"等相对移动，先由 `robot.read_state` 读取当前 `tcp_mm_deg`，在原位姿基础上累加偏移后再调用 `motion.move_pose`，禁止凭空猜测姿态欧拉角。
3. **执行后必须核对结果**：动作完成后检查返回的 `achieved_joints_deg` / `achieved_tcp_mm_deg` 与误差字段，必要时再次调用 `robot.read_state` 确认物理到达。
4. **遇异常立即停止**：如工具返回 `HANS_ESTOP_ACTIVE`、`HANS_ROBOT_ERROR` 或 `HANS_MOTION_OUTCOME_UNKNOWN`，立即停止后续动作并向操作员报告现场状态，禁止盲目重试。
5. **覆盖控制器地址**：如需连接非默认控制器地址，可在启动前设置环境变量 `HANS_E05_IP` / `HANS_E05_PORT` 或修改 `profiles/hans_e05_real/hans_e05.yaml`。
