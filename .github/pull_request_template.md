## Summary

-

## Validation

- [ ] `uv sync --frozen --extra test` succeeds.
- [ ] `uv run python -m unittest discover -s tests -v` passes.
- [ ] `uv run python -m unittest discover -s scripts -p test_release_line.py -v` passes.
- [ ] `uv build` succeeds and locked dependencies pass `pip-audit`.
- [ ] MuJoCo assets (`assets/mjcf/scene.xml`) load cleanly and `assets/SHA256SUMS` matches.
- [ ] No secrets, private recordings, machine paths, or personal data are included.
- [ ] Third-party asset provenance and notices are documented.

## Hardware safety

- [ ] This change cannot command physical hardware.
- [ ] Or: physical testing followed `SAFETY.md` (read-only telemetry or reduced-speed small motion with an operator at the emergency stop).

Describe any physical validation, affected joints, speed, limits, and observed behavior:
