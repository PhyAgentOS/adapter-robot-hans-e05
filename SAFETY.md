# Safety Guidelines — Han's Robot E05-L Pro

This adapter drives a physical 6-axis industrial/collaborative robotic arm (Elfin E05-L Pro, 950 mm reach). Follow these rules before enabling motion:

1. **Emergency stop & clearance**: Keep a physical emergency stop button in hand and clear all personnel and obstacles from the 950 mm reach envelope before issuing `motion.move_joints` or `motion.move_pose`.
2. **Read-only bring-up first**: Always invoke `robot.read_state` first to verify `enabled=true`, `error=false`, `estop=false`, `safety_guard=false`, and `moving=false`. You can set `safety.allow_motion: false` in `hans_e05.yaml` to enforce strict read-only monitoring.
3. **Conservative limits**: Default velocity/acceleration caps (`15% / 30%` joint, `50 / 150 mm/s` linear) and the Cartesian workspace box (`z_min >= 50 mm`) are enforced in software before any HRIF motion command is transmitted. Tighten `workspace_min_mm` / `workspace_max_mm` to match your physical cell.
4. **Cancellation & uncertain state**: Cancelling an active motion sends `GrpStop`. If controller telemetry is lost or standstill cannot be confirmed within `motion_timeout_s`, the tool reports terminal `unknown` rather than fabricating `cancelled` or `succeeded`; inspect the physical robot before retrying.
5. **Single controller client**: Avoid running competing TCP 10003 motion clients simultaneously while PAOS controls the arm.
