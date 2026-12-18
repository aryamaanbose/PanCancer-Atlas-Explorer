#!/usr/bin/env bash
set -euo pipefail
umask 077
ATLAS_WEB_DATA=$(realpath "${1:?Usage: bash launch_web.sh DATA_DIRECTORY [PORT]}")
export ATLAS_WEB_DATA
cd "$(dirname "${BASH_SOURCE[0]}")"
args=()
if [[ ${ATLAS_SNELLIUS_ONDEMAND:-0} == 1 ]]; then
    args+=(--server.corsAllowedOrigins=https://ondemand.snellius.surf.nl)
fi
exec "${ATLAS_PYTHON:-.venv/bin/python}" -m streamlit run online.py --server.address=127.0.0.1 --server.port="${2:-8503}" --server.headless=true "${args[@]}"
