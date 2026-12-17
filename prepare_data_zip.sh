#!/usr/bin/env bash
set -euo pipefail
umask 077
base="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python_cmd=${ATLAS_PYTHON:-"$base/.venv/bin/python"}
if [[ ${1:-} == --python ]]; then
    python_cmd=${2:?Pass an interpreter path after --python}
    shift 2
fi
printf 'Packaging Python  %s\n' "$python_cmd"
if ! command -v "$python_cmd" >/dev/null; then
    printf 'Cannot execute %s on %s. Check that the venv and its base Python are accessible on the compute node.\n' "$python_cmd" "$(hostname)" >&2
    ls -ld -- "$python_cmd" >&2 || true
    exit 1
fi
exec "$python_cmd" "$base/release.py" pack "$@"
