# Release handover

Use this guide for the sender. Direct recipients to [the main README](README.md). The code and data are two separate deliveries. Only the Explorer code goes to GitHub.

## 1. Prepare the data on Snellius

Leave the existing working checkout and virtual environment in place. Extract the new source ZIP into a fresh directory. The helper assumes the previous checkout is at `$HOME/projects/PanCancer-Atlas-Explorer` and the release H5AD is in `/scratch-shared/$USER/PanCancer-Atlas-Explorer`. Supply other paths via the variables below as needed. Confirm the destination has room for another roughly 70 GiB and check your quota. Shared scratch is temporary. Keep an approved durable copy of the source.

From the new source directory on Snellius, submit the packaging job using the scheduler flags for your allocation. Example for a Genoa allocation with a Slurm account variable already available, or supply the account yourself.

```bash
bash snellius_release.sh --partition=genoa --account=YOUR_ACCOUNT
```

The helper prints the chosen paths and checks the data structure. It uses the existing project Python if the new checkout has no virtual environment. The same interpreter path is passed directly to the batch script. Compare the **Preflight Python** line in your terminal with **Packaging Python** in the job log. Both the virtual environment and the base Python it links to need to be visible on the compute node. You do not have to activate the environment first.

The helper searches for the cache in the release folder first and the original project's data folder second. Choose the correct path explicitly if you keep multiple versions.

```bash
export ATLAS_PROJECT="$HOME/projects/PanCancer-Atlas-Explorer"
export ATLAS_DATA_DIR="/scratch-shared/$USER/PanCancer-Atlas-Explorer"
export ATLAS_CACHE_OVERRIDE="$ATLAS_DATA_DIR/atlas_cache"
export ATLAS_TSV_OVERRIDE="$ATLAS_PROJECT/data/sample_metadata_final.tsv"
export ATLAS_PYTHON="$ATLAS_PROJECT/.venv/bin/python"
export ATLAS_ZIP="$ATLAS_DATA_DIR/PanCancer-Atlas-Data.zip"
```

If you change a path above, rerun the submission command only if there is no active job. The helper never rebuilds the cache. On another cluster, set the Python environment via `bash install.sh` and submit from the code folder with `sbatch package.slurm "$DATA" "$OUTPUT/PanCancer-Atlas-Data.zip"`. Inside an existing compute allocation run `bash prepare_data_zip.sh "$DATA" "$OUTPUT/PanCancer-Atlas-Data.zip"` directly. The input directory layout is shown in the README. Optional `--cache PATH` and `--tsv FILE` select files stored elsewhere.

## 2. Verify packaging

Use the job ID that the helper printed. For example, replace JOB_ID below.

```bash
squeue -j JOB_ID
tail -F atlas_zip_JOB_ID.log
sacct -j JOB_ID --format=JobID,State,ExitCode,Elapsed,MaxRSS
```

The log appears when the job starts. Press Ctrl+C to stop following it. Look for **Ready to send**, a completed job with exit code 0, and both final files. A partial file indicates an incomplete build. Check the log, your quota and the job state before retrying. The packer refuses to overwrite existing files. Use a new output directory for another build.

If the submission check passes but an older job reports “Run bash install.sh or set ATLAS_PYTHON”, update the checkout with `git pull --ff-only` and resubmit once using the helper above. For direct Slurm submission with an external environment, use `sbatch package.slurm --python "$ATLAS_PYTHON" "$DATA" "$OUTPUT/PanCancer-Atlas-Data.zip"`. Set the interpreter to the absolute path inside the virtual environment and preserve its Python symlink.

The packer checks the expected 6,743,204 × 41,843 shape, CSR dimensions, required cache fields and sample linkage. It compares every cell and gene position and index to the source and compares UMAP coordinates and selected cell annotations in chunks. This catches many stale cache errors. It does not adjudicate scientific labels or independently verify the expression scale. Check the logged sample coverage against your reconciliation results. Confirm any unresolved clinical text, identifier sharing permissions, consent restrictions and data-use terms before transfer.

The packer streams only the H5AD, final TSV, five cache files and the data guide into a ZIP64-compatible archive. The packaged manifest uses a portable filename. Source files remain untouched. It creates an internal SHA-256 list and an archive digest, checks the ZIP CRC and publishes the final name only after a successful test. This needs space for one ZIP on the output filesystem. Large files use store mode to limit CPU cost. This archive is unencrypted on disk. Restrict access to the files and use approved encrypted transfer.

## 3. Download to an authorised workstation and send

Run these commands on the **local workstation**, in an approved private folder. Replace USER with your Snellius username. Use your institution's transfer host if different.

```bash
umask 077
mkdir atlas-transfer
cd atlas-transfer
ACCOUNT=USER
REMOTE="$ACCOUNT@snellius.surf.nl:/scratch-shared/$ACCOUNT/PanCancer-Atlas-Explorer"
rsync -avP "$REMOTE/PanCancer-Atlas-Data.zip" .
rsync -avP "$REMOTE/PanCancer-Atlas-Data.zip.sha256" .
shasum -a 256 -c PanCancer-Atlas-Data.zip.sha256
```

On Linux use `sha256sum -c PanCancer-Atlas-Data.zip.sha256`. Repeat the rsync command to resume an interrupted transfer. Do not send a file with a failing digest. See [SURF transfer instructions](https://servicedesk.surf.nl/wiki/pages/viewpage.action?pageId=101089476).

Sign in to [SURFfilesender](https://filesender.surf.nl/) with your institution and address the transfer to authorised recipients. Select the data ZIP and its matching SHA-256 file. Use the approved encryption option and communicate any password through a separate approved channel. Set a suitable expiry. If the new code has not yet been merged, include the matching code ZIP as a separate attachment so collaborators can run it immediately. Keep download tokens private. Never attach the atlas to a GitHub issue or release.

Suggested recipient message

> Please download the PanCancer Atlas data ZIP and its SHA-256 file into protected storage. Follow the matching Explorer README, starting at section 1. The archive includes the full H5AD, linked sample evidence and prebuilt cache. Use the Python launcher on a compute node. Please confirm that all checksums pass and the overview opens.

## 4. GitHub and reproducibility

The standalone ZIP includes `publish.sh`. Run `bash publish.sh` in the extracted code folder with an authenticated Git client. Use `bash publish.sh --ssh` if you use an SSH key. The helper clones the current remote into a separate temporary checkout, copies an explicit software file list, pushes a new review branch, then prints a comparison URL. Inspect the diff and merge the pull request there. It leaves the working atlas checkout, other local edits, remote default branch and existing GitHub Actions configuration alone. Confirm the workflow and the GHCR image tag for the merged commit before advertising container availability.

Before publishing, run the synthetic test suite. These tests include a deliberately misordered cache, a conflicting TSV and a round-trip of the release archive. Use an installed code directory.

```bash
.venv/bin/python -m unittest discover -s tests -v
```

To test interactively without private data, run the following in the Explorer directory. The fixture uses 22 artificial cells. Its counts have no research meaning. The release packer rejects it as a full atlas.

```bash
.venv/bin/python tests/synthetic.py "$PWD/data/synthetic"
bash launch.sh "$PWD/data/synthetic" 8501
```

If the cache ever needs regeneration, use a fresh output directory on a suitably sized compute job. Keep the known-good release untouched. Validate before packaging. No regeneration is needed for browser-only changes.

```bash
.venv/bin/python build_atlas_cache.py \
  --source "$DATA/pan_cancer_atlas_release.h5ad" --out "$NEW_CACHE"
.venv/bin/python release.py validate "$DATA" --cache "$NEW_CACHE"
```

Retain the release archive digest, source commit, package versions and approved recipient list in your private release records. For public issues use synthetic examples only.
