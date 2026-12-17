#!/usr/bin/env bash
#SBATCH --job-name=atlas_app
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --output=atlas_app_%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit this job from the repository directory}"
exec bash launch.sh "$@"
