#!/usr/bin/env bash
set -euo pipefail
umask 077
base="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python_cmd=${ATLAS_PYTHON:-"$base/.venv/bin/python"}
if ! command -v "$python_cmd" >/dev/null; then
    echo "Run bash install.sh or set ATLAS_PYTHON to your working Python." >&2
    exit 1
fi
exec "$python_cmd" "$base/release.py" pack "$@"
