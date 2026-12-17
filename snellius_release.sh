#!/usr/bin/env bash
# Submit from the new, separate code folder. Never rewrite the working checkout.
set -euo pipefail
umask 077
cd "$(dirname "${BASH_SOURCE[0]}")"
old="${ATLAS_PROJECT:-$HOME/projects/PanCancer-Atlas-Explorer}"
data="${ATLAS_DATA_DIR:-/scratch-shared/$USER/PanCancer-Atlas-Explorer}"
out="${ATLAS_ZIP:-$data/PanCancer-Atlas-Data.zip}"
[[ -r "$data/pan_cancer_atlas_release.h5ad" ]] || { echo "Set ATLAS_DATA_DIR to the directory containing pan_cancer_atlas_release.h5ad" >&2; exit 1; }
tsv="${ATLAS_TSV_OVERRIDE:-$data/sample_metadata_final.tsv}"
if [[ ! -r "$tsv" && -z "${ATLAS_TSV_OVERRIDE:-}" ]]; then tsv="$old/data/sample_metadata_final.tsv"; fi
[[ -r "$tsv" ]] || { echo "Set ATLAS_TSV_OVERRIDE to the final TSV" >&2; exit 1; }
cache="${ATLAS_CACHE_OVERRIDE:-}"
if [[ -z "$cache" ]]; then
    for option in "$data/atlas_cache" "$data/release_cache" "$data/atlas_release_cache" "$old/data/atlas_release_cache" "$old/data/release_cache" "$old/data/atlas_cache"; do
        if [[ -s "$option/manifest.json" && -s "$option/cells.parquet" ]]; then cache=$option; break; fi
    done
fi
[[ -s "$cache/manifest.json" ]] || { echo "Set ATLAS_CACHE_OVERRIDE to your release cache folder" >&2; exit 1; }
if [[ -e "$out" || -e "$out.partial" || -e "$out.sha256" ]]; then
    echo "An archive, checksum or partial already exists at $out. Inspect it first or set ATLAS_ZIP to another path." >&2; exit 1
fi
py=${ATLAS_PYTHON:-}
if [[ -z "$py" ]]; then
    if [[ -x .venv/bin/python ]]; then py="$PWD/.venv/bin/python"
    else py="$old/.venv/bin/python"; fi
fi
# Keep the venv symlink. Resolving it to the base executable drops venv packages.
if [[ "$py" != /* ]]; then py="$PWD/$py"; fi
[[ -f "$py" && -x "$py" ]] || { echo "Cannot run $py. Set ATLAS_PYTHON to a working Python path, or run bash install.sh." >&2; exit 1; }
printf 'Preflight Python  %s\n' "$py"
printf 'Atlas folder  %s\nSample TSV    %s\nCache         %s\nOutput        %s\n' "$data" "$tsv" "$cache" "$out"
"$py" release.py check "$data" --cache "$cache" --tsv "$tsv"
# Slurm may start the batch step with a different set of environment variables.
job=$(sbatch --parsable "$@" package.slurm --python "$py" "$data" "$out" --cache "$cache" --tsv "$tsv")
printf 'Job %s submitted. Monitor with squeue -j %s and tail -F atlas_zip_%s.log\n' "$job" "${job%%;*}" "${job%%;*}"
