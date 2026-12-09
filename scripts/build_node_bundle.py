#!/usr/bin/env python3
"""Build and validate a PAOS Forge 2 `directory_tar_gz` Node bundle for `robots_hans_e05`.

Produces:
  dist/robots_hans_e05-<version>-linux-x86_64.tar.gz
  dist/robots_hans_e05-<version>-linux-x86_64.tar.gz.sha256

Modes:
  --bundle-env   (Linux x86_64 release) Bundle standalone uv Python 3.12 with
                 dependencies installed directly into its site-packages (zero
                 `..` symlinks for strict PAOS Core v1.0.0 ArchiveValidator
                 compatibility).
  --unbundled    Package app + launcher + uv manifest only (runtime venv
                 synced lazily into XDG_CACHE_HOME on first start).
  --stage-only   Stage the bundle directory and run layout checks without
                 building a tar.gz or invoking `uv` (useful for local dry-runs).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import posixpath
import shutil
import stat
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT = "robots_hans_e05"
NODE_MANIFEST_DIR = REPO_ROOT / "nodes" / ENTRYPOINT
LAUNCHER_SRC = NODE_MANIFEST_DIR / "launcher.sh"
VERIFY_SRC = NODE_MANIFEST_DIR / "verify.py"
APP_PKG_SRC = REPO_ROOT / "src" / "hans_e05_nodes"

APP_IGNORE_NAMES: set[str] = {
    "__pycache__",
    "tests",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".DS_Store",
}

PRUNE_SITE_DIR_NAMES: set[str] = {
    "__pycache__",
    "tests",
    "test",
    "testing",
    "examples",
    "benchmarks",
}

MAX_DIRECTORY_ARCHIVE_MEMBERS = 50_000


def _copy_app_tree(app_dst: Path) -> None:
    if not APP_PKG_SRC.is_dir():
        raise FileNotFoundError(f"Missing required adapter package directory: {APP_PKG_SRC}")
    app_dst.mkdir(parents=True, exist_ok=True)

    def _ignore(_directory: str, entries: list[str]) -> set[str]:
        return {
            name
            for name in entries
            if name in APP_IGNORE_NAMES or name.endswith((".pyc", ".pyo"))
        }

    shutil.copytree(APP_PKG_SRC, app_dst / "hans_e05_nodes", ignore=_ignore, symlinks=False)


def _prune_site_packages(site_packages_dir: Path) -> None:
    if not site_packages_dir.is_dir():
        return
    for root, dirs, files in os.walk(site_packages_dir, topdown=True):
        root_path = Path(root)
        for dname in list(dirs):
            if dname not in PRUNE_SITE_DIR_NAMES:
                continue
            if dname == "__pycache__" or dname in {"tests", "test", "testing"}:
                rel_parts = (root_path / dname).relative_to(site_packages_dir).parts
                if dname == "testing" and rel_parts and rel_parts[0] in {"numpy", "pyarrow"}:
                    continue
                shutil.rmtree(root_path / dname, ignore_errors=True)
                dirs.remove(dname)
        for fname in files:
            if fname.endswith((".pyc", ".pyo")):
                try:
                    (root_path / fname).unlink()
                except OSError:
                    pass


def _prune_standalone_python(py_root: Path) -> None:
    """Remove unused stdlib test/GUI/terminfo trees from bundled standalone CPython.

    In particular, `share/terminfo` contains case-colliding entries (`a` vs `A`,
    etc.) that violate PAOS archive rules, and headless Dora nodes never need
    `tkinter`, `idlelib`, `turtledemo`, or CPython's internal `test` suite.
    """
    for rel in ("share/terminfo", "share/man", "share/doc", "include"):
        target = py_root / rel
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
    for py_lib in py_root.glob("lib/python*"):
        for sub in ("test", "idlelib", "tkinter", "turtledemo", "ensurepip"):
            t = py_lib / sub
            if t.exists():
                shutil.rmtree(t, ignore_errors=True)
        _prune_site_packages(py_lib / "site-packages")
    for root, dirs, files in os.walk(py_root, topdown=True):
        root_path = Path(root)
        if "__pycache__" in dirs:
            shutil.rmtree(root_path / "__pycache__", ignore_errors=True)
            dirs.remove("__pycache__")
        for fname in files:
            if fname.endswith((".pyc", ".pyo", ".a")):
                try:
                    (root_path / fname).unlink()
                except OSError:
                    pass


def _sanitize_symlinks(bundle_root: Path) -> None:
    """Ensure every symlink inside `bundle_root` is relative and contains NO `..` segments.

    PAOS Core v1.0.0 `ArchiveValidator` rejects any symlink whose linkname
    contains `..` (even when resolving inside the archive). Any symlink that
    would require `..` or points outside `bundle_root` is dereferenced by
    copying its target instead.
    """
    resolved_root = bundle_root.resolve()
    for root, dirs, files in os.walk(bundle_root, topdown=False):
        root_path = Path(root)
        for name in files + dirs:
            link_path = root_path / name
            if not link_path.is_symlink():
                continue
            raw_target = os.readlink(link_path)
            target_abs = (
                Path(raw_target).resolve()
                if os.path.isabs(raw_target)
                else (link_path.parent / raw_target).resolve()
            )
            try:
                target_abs.relative_to(resolved_root)
                inside = True
            except ValueError:
                inside = False

            if inside:
                rel_link = os.path.relpath(target_abs, link_path.parent.resolve())
                if ".." not in PurePosixPath(rel_link).parts:
                    link_path.unlink()
                    link_path.symlink_to(rel_link)
                    continue

            # Outside bundle_root OR would require `..`: dereference safely
            if not target_abs.exists():
                link_path.unlink()
                continue
            link_path.unlink()
            if target_abs.is_dir():
                shutil.copytree(target_abs, link_path, symlinks=False)
            else:
                shutil.copy2(target_abs, link_path)


def _read_manifest_dependencies(pyproject_path: Path) -> list[str]:
    import tomllib

    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    deps = data.get("project", {}).get("dependencies", [])
    if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
        raise ValueError(f"Invalid [project].dependencies in {pyproject_path}")
    return deps


def _install_bundled_env(
    bundle_root: Path,
    env_dir: Path,
    *,
    python_version: str,
    standalone_python_dir: Path | None = None,
) -> None:
    if platform.system().lower() != "linux" or platform.machine().lower() not in {"x86_64", "amd64"}:
        raise RuntimeError(
            f"--bundle-env must run on Linux x86_64 (current: {platform.system()} {platform.machine()}). "
            "Use --stage-only or --unbundled for local macOS verification."
        )
    if shutil.which("uv") is None:
        raise RuntimeError("'uv' is required in PATH for --bundle-env builds.")

    python_install_dir = env_dir / "python"
    python_install_dir.mkdir(parents=True, exist_ok=True)

    run_env = os.environ.copy()
    run_env["UV_LINK_MODE"] = "copy"

    src_py_root: Path | None = None
    if standalone_python_dir is not None:
        src_py_root = standalone_python_dir.expanduser().resolve()
    else:
        found = subprocess.run(
            ["uv", "python", "find", "--managed-python", python_version],
            env=run_env,
            text=True,
            capture_output=True,
        )
        if found.returncode == 0 and found.stdout.strip():
            src_py_root = Path(found.stdout.strip()).resolve().parents[1]

    if src_py_root is not None and src_py_root.is_dir():
        dst_py_root = python_install_dir / src_py_root.name
        shutil.copytree(src_py_root, dst_py_root, symlinks=True)
    else:
        run_env["UV_PYTHON_INSTALL_DIR"] = str(python_install_dir)
        run_env["UV_PYTHON_DOWNLOADS"] = "automatic"
        subprocess.run(
            ["uv", "python", "install", python_version],
            env=run_env,
            check=True,
        )
        found_exe = subprocess.check_output(
            ["uv", "python", "find", "--managed-python", python_version],
            env=run_env,
            text=True,
        ).strip()
        dst_py_root = Path(found_exe).resolve().parents[1]

    py_candidates = sorted(dst_py_root.glob("bin/python3.*"))
    py_exe = str(
        next((p for p in py_candidates if p.name.count(".") == 1), dst_py_root / "bin" / "python3")
    )

    # Install dependencies directly into the bundled standalone CPython site-packages
    # (no separate venv -> zero `../../python/...` symlinks).
    deps = _read_manifest_dependencies(env_dir / "pyproject.toml")
    subprocess.run(
        ["uv", "pip", "install", "--python", py_exe, "--break-system-packages", *deps],
        env=run_env,
        check=True,
    )

    for py_root in python_install_dir.iterdir():
        if py_root.is_dir() and not py_root.is_symlink():
            _prune_standalone_python(py_root)
    _sanitize_symlinks(bundle_root)


def stage_bundle(
    stage_parent: Path,
    *,
    bundle_env: bool,
    python_version: str,
    standalone_python_dir: Path | None = None,
) -> Path:
    bundle_root = stage_parent / ENTRYPOINT
    if bundle_root.exists():
        shutil.rmtree(bundle_root)
    bundle_root.mkdir(parents=True, exist_ok=True)

    # 1) Executable entrypoint launcher
    launcher_dst = bundle_root / ENTRYPOINT
    shutil.copy2(LAUNCHER_SRC, launcher_dst)
    launcher_dst.chmod(
        stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH
    )

    # 2) Adapter Python sources
    _copy_app_tree(bundle_root / "app")

    # 3) Runtime metadata + verifier
    runtime_dir = bundle_root / "runtime"
    env_dir = runtime_dir / "env"
    env_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(VERIFY_SRC, runtime_dir / "verify.py")

    for fname in (".python-version", "pyproject.toml"):
        src = NODE_MANIFEST_DIR / fname
        if src.is_file():
            shutil.copy2(src, env_dir / fname)

    if bundle_env:
        _install_bundled_env(
            bundle_root,
            env_dir,
            python_version=python_version,
            standalone_python_dir=standalone_python_dir,
        )
    else:
        _sanitize_symlinks(bundle_root)

    return bundle_root


def validate_node_archive(archive_path: Path, entrypoint: str = ENTRYPOINT) -> list[str]:
    """Validate PAOS `directory_tar_gz` archive rules (including PAOS Core v1.0.0 ArchiveValidator)."""
    errors: list[str] = []
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()

    if not members:
        return ["archive is empty"]
    if len(members) > MAX_DIRECTORY_ARCHIVE_MEMBERS:
        errors.append(
            f"directory archive has more than {MAX_DIRECTORY_ARCHIVE_MEMBERS} members: {len(members)}"
        )

    names: set[str] = set()
    lower_names: set[str] = set()
    root = entrypoint
    prefix = f"{root}/"

    for member in members:
        p = PurePosixPath(member.name)
        if not member.name or p.is_absolute() or ".." in p.parts:
            errors.append(f"unsafe member path: {member.name!r}")
        if member.name in names:
            errors.append(f"duplicate member path: {member.name!r}")
        names.add(member.name)
        low = member.name.lower()
        if low in lower_names:
            errors.append(f"case-colliding member path: {member.name!r}")
        lower_names.add(low)

        if member.name != root and not member.name.startswith(prefix):
            errors.append(f"member outside single root {root!r}: {member.name!r}")
        if member.islnk():
            errors.append(f"hard links are not allowed: {member.name!r}")
        elif member.issym():
            link_path = PurePosixPath(member.linkname)
            if link_path.is_absolute():
                errors.append(f"absolute symlink is not allowed: {member.name!r}")
            elif ".." in link_path.parts:
                errors.append(
                    f"parent-traversal symlink is rejected by PAOS v1.0.0 ArchiveValidator: "
                    f"{member.name!r} -> {member.linkname!r}"
                )
            else:
                target = posixpath.normpath(
                    posixpath.join(posixpath.dirname(member.name), member.linkname)
                )
                if target != root and not target.startswith(prefix):
                    errors.append(f"symlink escapes archive root: {member.name!r} -> {member.linkname!r}")
        elif not (member.isfile() or member.isdir()):
            errors.append(f"special file is not allowed: {member.name!r}")

    exe_name = f"{root}/{entrypoint}"
    exe = next((m for m in members if m.name == exe_name), None)
    if exe is None or not exe.isfile():
        errors.append(f"missing regular entrypoint file: {exe_name!r}")
    elif not (exe.mode & 0o111):
        errors.append(f"entrypoint is not executable: {exe_name!r}")
    return errors


def _tar_filter(info: tarfile.TarInfo) -> tarfile.TarInfo:
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    return info


def pack_tar_gz(bundle_root: Path, output_path: Path) -> tuple[int, str]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(output_path, "w:gz", dereference=False) as tf:
        tf.add(bundle_root, arcname=ENTRYPOINT, filter=_tar_filter)
    digest = hashlib.sha256()
    with output_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return output_path.stat().st_size, digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="2.0.0", help="Node artifact SemVer version")
    parser.add_argument("--platform", default="linux", help="Target OS tag in artifact filename")
    parser.add_argument("--arch", default="x86_64", help="Target arch tag in artifact filename")
    parser.add_argument("--python-version", default="3.12", help="Python version for --bundle-env")
    parser.add_argument("--standalone-python-dir", type=Path, default=None, help="Optional pre-installed uv CPython dir")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "dist")

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--bundle-env", action="store_true", help="Bundle relocatable Python 3.12 + deps (Linux x86_64)")
    mode.add_argument("--unbundled", action="store_true", help="Package without bundled runtime (lazy uv sync)")
    mode.add_argument("--stage-only", action="store_true", help="Stage directory only and print layout summary")

    parser.add_argument("--stage-dir", type=Path, default=None, help="Keep staged directory at this path")
    args = parser.parse_args()

    bundle_env = args.bundle_env
    if not (args.bundle_env or args.unbundled or args.stage_only):
        bundle_env = True

    tmp_ctx = None
    if args.stage_dir is not None:
        stage_parent = args.stage_dir.resolve()
        stage_parent.mkdir(parents=True, exist_ok=True)
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="hans_e05_node_stage_")
        stage_parent = Path(tmp_ctx.name)

    try:
        bundle_root = stage_bundle(
            stage_parent,
            bundle_env=bundle_env,
            python_version=args.python_version,
            standalone_python_dir=args.standalone_python_dir,
        )
        file_count = sum(1 for _ in bundle_root.rglob("*"))

        if args.stage_only:
            exe = bundle_root / ENTRYPOINT
            report = {
                "mode": "stage-only",
                "stage_root": str(bundle_root),
                "entrypoint_executable": bool(exe.is_file() and os.access(exe, os.X_OK)),
                "entry_count": file_count,
            }
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["entrypoint_executable"] else 1

        artifact_name = f"{ENTRYPOINT}-{args.version}-{args.platform}-{args.arch}.tar.gz"
        output_path = (args.output_dir / artifact_name).resolve()
        size_bytes, sha256 = pack_tar_gz(bundle_root, output_path)
        errors = validate_node_archive(output_path, entrypoint=ENTRYPOINT)

        sha_file = output_path.with_suffix(".gz.sha256")
        sha_file.write_text(f"{sha256}  {output_path.name}\n", encoding="utf-8")

        report = {
            "artifact_id": f"{ENTRYPOINT}-{args.version}-{args.platform}-{args.arch}",
            "archive": str(output_path),
            "size_bytes": size_bytes,
            "sha256": sha256,
            "bundled_env": bundle_env,
            "node_archive_valid": not errors,
            "errors": errors,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if not errors else 1
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
