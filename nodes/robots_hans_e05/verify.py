#!/usr/bin/env python3
"""Runtime verification helper for the packaged `robots_hans_e05` Node."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

REQUIRED_MODULES: tuple[str, ...] = (
    "dora",
    "pyarrow",
    "forge_common",
    "forge_msgs",
    "forge_tool",
    "forge_tool.dora",
    "numpy",
    "yaml",
)

APP_MODULES: tuple[str, ...] = (
    "hans_e05_nodes",
    "hans_e05_nodes.config",
    "hans_e05_nodes.driver",
    "hans_e05_nodes.registration",
    "hans_e05_nodes.service",
    "hans_e05_nodes.tools",
    "hans_e05_nodes.main",
)


def check_imports(modules: tuple[str, ...]) -> tuple[dict[str, str], list[str]]:
    versions: dict[str, str] = {}
    errors: list[str] = []
    for mod_name in modules:
        try:
            mod = importlib.import_module(mod_name)
            ver = getattr(mod, "__version__", None) or getattr(mod, "VERSION", None) or "ok"
            versions[mod_name] = str(ver)
        except Exception as exc:
            errors.append(f"{mod_name}: {type(exc).__name__}: {exc}")
    return versions, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-dir", type=Path, default=Path(__file__).resolve().parents[1] / "app")
    args = parser.parse_args()

    versions, dep_errors = check_imports(REQUIRED_MODULES)

    app_errors: list[str] = []
    if not args.app_dir.is_dir():
        app_errors.append(f"missing app_dir: {args.app_dir}")
    else:
        app_str = str(args.app_dir.resolve())
        if app_str not in sys.path:
            sys.path.insert(0, app_str)
        app_versions, app_errors = check_imports(APP_MODULES)
        versions.update(app_versions)

    errors: list[str] = []
    if sys.version_info[:2] != (3, 12):
        errors.append(f"expected Python 3.12, got {sys.version.split()[0]}")
    errors.extend(dep_errors)
    errors.extend(app_errors)

    report = {
        "ok": not errors,
        "python": sys.version.split()[0],
        "modules": versions,
        "errors": errors,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
