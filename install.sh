#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
"${PYTHON:-python3}" -c 'import sys; sys.exit("Use Python 3.12 for this release") if sys.version_info[:2] != (3,12) else None'
if [[ ! -x .venv/bin/python ]]; then
  "${PYTHON:-python3}" -m venv .venv
fi
.venv/bin/python -c 'import sys; assert sys.version_info[:2] == (3,12), "Use a fresh code directory with Python 3.12"'
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -c 'import streamlit,duckdb,h5py,anndata,plotly,pyarrow,scipy; print("Explorer dependencies OK")'
