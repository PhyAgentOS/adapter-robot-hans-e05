# `config/calibration/`

Store local workcell calibration outputs here (for example, hand-eye extrinsics `T_base_cam`, camera intrinsics, and active end-effector TCP offsets).

## Rules

- **Do not commit** site-specific calibration files containing private hostnames, camera serial numbers, or unredacted recordings.
- Keep example templates only in Git, and record the calibration method, date, reprojection/touch error, and active controller TCP offset in your site deployment notes.
- Refer to `docs/mdh.md` for the canonical URDF flange transform (`t_ee = [0, 0, 0.1565] m`) and live FK cross-check results.
