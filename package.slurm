#!/usr/bin/env bash
#SBATCH --job-name=atlas_zip
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=12G
#SBATCH --time=04:00:00
#SBATCH --output=atlas_zip_%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit this job from the repository directory}"
exec bash prepare_data_zip.sh "$@"
