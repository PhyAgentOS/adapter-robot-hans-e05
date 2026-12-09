# Releasing `adapter-robot-hans-e05`

## Versioning and Release Line Policy

This repository follows Semantic Versioning aligned with the PhyAgentOS Forge
release line convention:

| Branch | Forge line | Dora line | Tag format | GitHub Release title |
| --- | --- | --- | --- | --- |
| `main` | `2.x` (`forge_version: 2`) | `dora-rs 1.0.x` | `v2.Y.Z` | `v2.Y.Z (Forge 2.x)` |
| `stable/1.x` (if maintained) | `1.x` (`forge_version: 1`) | `dora-rs 0.4.x` | `v1.Y.Z` | `v1.Y.Z (Forge 1.x)` |

- Public tags are immutable annotated tags (`git tag -a v2.0.0 -m "Release v2.0.0 (Forge 2.x)"`).
- Never reuse, move, or overwrite a published tag, wheel, Node artifact, or Skill version.
- Update `project.version` in `pyproject.toml`, `nodes/robots_hans_e05/pyproject.toml`,
  `src/hans_e05_nodes/__init__.py`, regenerate `uv.lock`, and add a dated section
  in `CHANGELOG.md` before tagging.

## Pre-Release Verification

Run from a clean, reviewed commit on Python 3.12:

```bash
uv lock --check
uv sync --frozen --extra test
uv run python -m unittest discover -s tests -v
uv run python -m unittest discover -s scripts -p test_release_line.py -v
uv run python -c "import dora, forge_common, forge_msgs, forge_tool, hans_e05_nodes"
uv run python -c "import mujoco; m = mujoco.MjModel.from_xml_path('assets/mjcf/scene.xml'); print(m.nq, m.nu)"
uv build
uv export --frozen --format requirements-txt --no-dev --no-emit-project \
  --output-file /tmp/robots-hans-e05-requirements.txt
uvx --python 3.12 pip-audit --requirement /tmp/robots-hans-e05-requirements.txt
```

## GitHub Release Naming & Workflow

Trigger `.github/workflows/release.yml` (**Build versioned release**) via
`workflow_dispatch` with:

- `release_line`: `2.x`
- `tag`: `v2.0.0` (existing annotated tag on `main`)
- `build_binaries`: `true` (optional; builds the self-contained Linux x86_64
  `directory_tar_gz` PAOS Node archive)

This creates a draft GitHub Release titled **`v2.0.0 (Forge 2.x)`** containing
standardized assets:

- `adapter-robot-hans-e05-forge-2.x-v2.0.0-source.tar.gz`
- `robots_hans_e05-2.0.0-py3-none-any.whl`
- `robots_hans_e05-2.0.0.tar.gz`
- `robots_hans_e05-2.0.0-linux-x86_64.tar.gz` + `.sha256` (when `build_binaries: true`)
- `release-metadata.json`
- `source-SHA256SUMS.txt`

Review the draft notes, checksums, and hardware validation status before
publishing.

## PAOS Resource Platform Managed Releases

When `robots_hans_e05` is registered on the PAOS Resource Platform, the platform
service automatically publishes an immutable managed release tagged
`paos-file-<file_id>` containing `artifact.bin`. Do not rename, edit, or delete
platform-managed `paos-file-*` tags or releases; they coexist alongside the
versioned `vX.Y.Z (Forge 2.x)` GitHub Releases.

After a versioned release commit lands on `main`, backfill `metadata.source` on
the corresponding PAOS Resource Platform Node version pointing to the merged
commit SHA (or annotated `vX.Y.Z` tag).
