# `real_basic_motion` — Real E05-L Pro Forge 2 Workflow

Runs the published PAOS Forge 2 **Gateway (`2.0.3`)** wired to **`robots_hans_e05` (`2.0.0`)** over Dora 1.x (`dora-cli 1.0.1`), exposing `robot.read_state`, `motion.move_joints`, `motion.move_pose`, and `io.set_do` at `http://127.0.0.1:19004`.

## Launch via Forge CLI (Recommended)

```bash
forge skill install hans-e05-arm --version 2.0.0
forge skill start hans-e05-arm --profile hans_e05_real
```

## Launch Directly with Dora 1.x

Set `FORGE_RUNTIME_BIN` to the directory containing `gateway` (`2.0.3`) and `robots_hans_e05` (`2.0.0`), and `PAOS_SKILL_ROOT` to `skill-template/`:

```bash
dora run examples/03_workflows/real_basic_motion/dataflow.real.yaml
```

## Read-Only Health Check (Zero Motion)

```bash
curl -sS -X POST http://127.0.0.1:19004/tools/robot.hans_e05/read_state:invoke \
  -H "Content-Type: application/json" -d '{}'
```
