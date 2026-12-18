#!/usr/bin/env bash
set -euo pipefail
umask 077
data=$(realpath "${1:?Usage: bash launch.sh DATA_DIRECTORY [PORT]}")
port=${2:-8501}
[[ "$port" =~ ^[1-9][0-9]{0,4}$ && "$port" -le 65535 ]] || { echo 'Specify a valid port, e.g. 8501' >&2; exit 2; }
cd "$(dirname "${BASH_SOURCE[0]}")"
py=${ATLAS_PYTHON:-.venv/bin/python}
if ! command -v "$py" >/dev/null; then echo "Run bash install.sh first or set ATLAS_PYTHON." >&2; exit 1; fi
export ATLAS_SOURCE="$data/pan_cancer_atlas_release.h5ad"
export ATLAS_CACHE="${ATLAS_CACHE_OVERRIDE:-$data/atlas_cache}"
export ATLAS_SAMPLE_METADATA="${ATLAS_TSV_OVERRIDE:-$data/sample_metadata_final.tsv}"
"$py" release.py check "$data" --cache "$ATLAS_CACHE" --tsv "$ATLAS_SAMPLE_METADATA"
printf 'Node %s | port %s\n' "$(hostname -f || hostname)" "$port"
origin_args=()
if [[ ${ATLAS_SNELLIUS_ONDEMAND:-0} == 1 ]]; then
    origin_args+=(--server.corsAllowedOrigins=https://ondemand.snellius.surf.nl)
fi
exec "$py" -m streamlit run app.py --server.address=127.0.0.1 --server.port="$port" --server.headless=true --browser.gatherUsageStats=false "${origin_args[@]}"
