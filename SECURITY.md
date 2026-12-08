# Security policy

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability. Use GitHub's private
vulnerability reporting for `PhyAgentOS/adapter-robot-hans-e05`. Include
affected versions, reproduction steps, impact, and any suggested mitigation.

## Deployment boundary

`robots_hans_e05` is a Dora ToolEndpoint adapter node exposing `robot.hans_e05`
(`read_state`, `move_joints`, `move_pose`, and `set_do`) over controller HRIF
TCP/IP (`10003`) behind a local Forge Gateway (`127.0.0.1:19004`). Neither HRIF
TCP nor Gateway HTTP provides built-in authentication or TLS.

- Run this adapter only on trusted control hosts within an isolated robot
  network segment.
- Do not expose Gateway ports (`19004`), Dora ports, or HRIF TCP (`10003`) to
  untrusted networks.
- Software workspace bounds, speed caps, and DO allowlists in `hans_e05.yaml`
  are secondary guardrails only; hardware emergency stop, controller safety
  limits, and physical workspace clearance remain mandatory (see `SAFETY.md`).
- Never commit credentials, private network identifiers, personal paths, or
  unredacted site recordings to the repository.

Security fixes are supported on the latest released Forge 2 version.
