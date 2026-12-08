#!/usr/bin/env bash
# Self-contained relocatable launcher for the PAOS `robots_hans_e05` Node.
#
# Layout inside `robots_hans_e05-<version>-linux-x86_64.tar.gz`:
#   robots_hans_e05/
#   ├── robots_hans_e05             # this script (0755)
#   ├── app/
#   │   └── hans_e05_nodes/         # adapter package
#   └── runtime/
#       ├── verify.py
#       └── env/
#           ├── .python-version
#           ├── pyproject.toml
#           └── python/             # bundled standalone CPython 3.12 with site-packages (when --bundle-env)
#
# Supported CLI flags:
#   --check-env        Verify runtime & adapter imports and exit.
#   --prepare          Ensure unbundled uv venv is synced (no-op if bundled) and exit.
set -euo pipefail

# Resolve symlinks so invocation via `${FORGE_RUNTIME_BIN}/robots_hans_e05` finds the bundle root.
SOURCE="${BASH_SOURCE[0]}"
while [[ -L "${SOURCE}" ]]; do
  DIR="$(cd -P -- "$(dirname -- "${SOURCE}")" && pwd)"
  SOURCE="$(readlink "${SOURCE}")"
  [[ "${SOURCE}" != /* ]] && SOURCE="${DIR}/${SOURCE}"
done
NODE_ROOT="$(cd -P -- "$(dirname -- "${SOURCE}")" && pwd)"
APP_DIR="${NODE_ROOT}/app"
RUNTIME_DIR="${NODE_ROOT}/runtime"
ENV_DIR="${RUNTIME_DIR}/env"

# Isolate from host Python site-packages and Conda/venv overrides.
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE CONDA_PREFIX VIRTUAL_ENV || true
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1

# Prepend bundled standalone Python lib directory if present (for libpython3.12.so).
if [[ -d "${ENV_DIR}/python" ]]; then
  while IFS= read -r libdir; do
    export LD_LIBRARY_PATH="${libdir}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
  done < <(find "${ENV_DIR}/python" -maxdepth 3 -type d -name lib 2>/dev/null || true)
fi

resolve_python() {
  # Primary bundled layout: packages installed directly in standalone CPython (zero `..` symlinks).
  if [[ -d "${ENV_DIR}/python" ]]; then
    local py_bin
    py_bin="$(find "${ENV_DIR}/python" -maxdepth 3 -path '*/bin/python3.12' -type f -perm -u+x 2>/dev/null | sort | head -n 1 || true)"
    if [[ -n "${py_bin}" && -x "${py_bin}" ]]; then
      echo "${py_bin}"
      return 0
    fi
  fi

  if [[ -x "${ENV_DIR}/venv/bin/python" ]]; then
    echo "${ENV_DIR}/venv/bin/python"
    return 0
  fi

  # Fallback for --unbundled archives: create a content-addressed cache venv via uv.
  if ! command -v uv >/dev/null 2>&1; then
    echo "[robots_hans_e05] ERROR: bundled Python not found and 'uv' is not in PATH." >&2
    return 1
  fi

  local manifest_hash="nomani"
  if [[ -f "${ENV_DIR}/pyproject.toml" ]]; then
    manifest_hash="$(sha256sum "${ENV_DIR}/pyproject.toml" 2>/dev/null | awk '{print substr($1,1,16)}' || shasum -a 256 "${ENV_DIR}/pyproject.toml" | awk '{print substr($1,1,16)}')"
  fi
  local cache_root="${XDG_CACHE_HOME:-${HOME}/.cache}/phyagentos/robots_hans_e05/${manifest_hash}"
  local venv_dir="${cache_root}/venv"
  local stamp="${venv_dir}/.synced"

  if [[ ! -x "${venv_dir}/bin/python" || ! -f "${stamp}" ]]; then
    mkdir -p "${cache_root}"
    UV_PROJECT_ENVIRONMENT="${venv_dir}" uv sync --project "${ENV_DIR}" --no-dev >&2
    touch "${stamp}"
  fi
  echo "${venv_dir}/bin/python"
}

MODE="run"
PASSTHROUGH=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check-env)
      MODE="check"
      shift
      ;;
    --prepare)
      MODE="prepare"
      shift
      ;;
    *)
      PASSTHROUGH+=("$1")
      shift
      ;;
  esac
done

PYTHON_BIN="$(resolve_python)"

if [[ "${MODE}" == "prepare" ]]; then
  echo "[robots_hans_e05] runtime ready: ${PYTHON_BIN}"
  exit 0
fi

export PYTHONPATH="${APP_DIR}"

if [[ "${MODE}" == "check" ]]; then
  exec "${PYTHON_BIN}" -s -u "${RUNTIME_DIR}/verify.py" --app-dir "${APP_DIR}" "${PASSTHROUGH[@]}"
fi

exec "${PYTHON_BIN}" -s -u -m hans_e05_nodes.main "${PASSTHROUGH[@]}"
