# `vr_teleoperation` — VR Cartesian Teleoperation Templates

Provides Forge 2 Dora 1.x workflow templates (`dataflow.sim.yaml`, `dataflow.real.yaml`) paired with `config/vr.example.yaml` and `docs/mdh.md` (`MDH`, `rotation`, `scale`, `t_ee`).

> **Site Status**: `N/A` (`-`) — no VR headset is deployed in the current workcell. Keep `vr_teleoperation.enabled: false` in `config/vr.example.yaml` until VR axis mapping (`rotation`), displacement scaling (`scale`), and end-effector offset (`t_ee`) are calibrated and validated in MuJoCo simulation (`dataflow.sim.yaml`) first.
