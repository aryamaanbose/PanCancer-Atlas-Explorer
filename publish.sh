#!/usr/bin/env bash
# Publish only reviewed code to a new remote branch without touching your existing checkout.
set -euo pipefail
src=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo=aryamaanbose/PanCancer-Atlas-Explorer
remote="https://github.com/$repo.git"
old="${ATLAS_PROJECT:-$HOME/projects/PanCancer-Atlas-Explorer}"
existing=$(git -C "$old" remote get-url origin 2>/dev/null || true)
if [[ "$existing" == "git@github.com:$repo.git" || "$existing" == "git@github.com:$repo" || "${1:-}" == "--ssh" ]]; then remote="git@github.com:$repo.git"; fi
branch="atlas-release-$(date -u +%Y%m%d-%H%M%S)"
work=$(mktemp -d "${TMPDIR:-/tmp}/atlas-publish.XXXXXXXX")
git clone --single-branch "$remote" "$work/repo"
cd "$work/repo"
base=$(git branch --show-current)
git switch -c "$branch"
files=(README.md WEB.md online.py lightweight.py web_bundle.py benchmark_web.py launch_web.sh tests/test_web.py DATA_README.md MAINTAINERS.md app.py portal.py polish.py study.py cohort.py expression.py exports.py build_atlas_cache.py requirements.txt Dockerfile compose.yaml .gitignore .dockerignore .streamlit/config.toml install.sh launch.sh launch.slurm release.py prepare_data_zip.sh snellius_release.sh package.slurm tests/synthetic.py tests/test_release.py)
mkdir -p tests .streamlit
for f in "${files[@]}"; do
    if [[ -L "$f" || -L "$src/$f" ]]; then echo "Symlink refused for $f" >&2; exit 1; fi
    cp "$src/$f" "$f"
done
git add -- "${files[@]}"
git diff --cached --stat
if git diff --cached --quiet; then echo "Remote already contains these files."; exit 0; fi
git commit -m 'Add study comparisons, sample evidence, compute-node launch and verified atlas handover'
git push -u origin "$branch"
printf 'Review and merge the changes here\nhttps://github.com/%s/compare/%s...%s?expand=1\n' "$repo" "$base" "$branch"
