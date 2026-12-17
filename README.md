# PanCancer Atlas Explorer

Explore **6,743,204 cells and 41,843 features** across cancer studies. Use the browser to find suitable studies, check sample provenance, compare cell populations and export a cohort for analysis.

**Start here if you received a SURFfilesender link.** You need the private data ZIP and the matching Explorer code. The GitHub download contains the app, documentation and synthetic tests. The separate data ZIP contains the full expression matrix, matching cache and reconciled sample annotations. No permanent web server or GPU is needed.

[Receive the data](#1-receive-the-data) · [Install](#2-install-the-explorer-once) · [Start a job](#3-launch-on-a-compute-node) · [Open the browser](#4-open-the-app-and-finish-the-session) · [Research workflows](#5-explore-a-research-question) · [Exports](#6-continue-in-python-or-r) · [Containers](#7-container-options) · [Troubleshooting](#8-troubleshooting)

## 1. Receive the data

1. Open the private SURFfilesender email from the atlas team. Download **PanCancer-Atlas-Data.zip** and **PanCancer-Atlas-Data.zip.sha256** individually. If prompted for a password, use the one provided privately by the sender. Keep the original filenames. If your browser extracts ZIPs automatically, retain the original archive for verification.
2. Store these files in a new, access-controlled directory. To run on Helios, transfer both files to approved durable storage visible from the compute node. A ZIP around 70 GiB plus its extracted copy can need over 140 GiB. Plan for **at least 160 GiB free** on that filesystem and check your own quota. Keep research files and exports outside your Git clone. Never post data or the transfer link in an issue.
3. If using a workstation to transfer files to the cluster, run the following from the local download directory. Replace the username, transfer host and existing remote directory. Use your institution's file transfer client if SSH transfers are unavailable.

```bash
rsync -avP PanCancer-Atlas-Data.zip PanCancer-Atlas-Data.zip.sha256 \
  USER@TRANSFER_HOST:/absolute/project/path/incoming/
```

4. In the receiving environment, use a compute or transfer node approved for large reads. The commands below assume Linux, Bash and a ZIP64-capable extractor. Set `INCOMING` and `DATA` to your own absolute paths. Choose a **new** extraction directory. Stop on any failure. The archive contains the files at its root, so there is no extra folder to descend into.

```bash
export INCOMING=/absolute/project/path/incoming
export DATA=/absolute/project/path/PanCancer-Atlas-Data
(
  set -eu
  umask 077
  cd "$INCOMING"
  sha256sum -c PanCancer-Atlas-Data.zip.sha256
  mkdir "$DATA"
  python3 -m zipfile -e PanCancer-Atlas-Data.zip "$DATA"
  cd "$DATA"
  sha256sum -c SHA256SUMS.txt
)
```

Both checks read large files and can take time. On macOS replace `sha256sum` with `shasum -a 256`. Every entry must say **OK**. If verification fails, keep the original transfer, check filenames and ask for a fresh copy before proceeding. A checksum detects corruption. Confirm the sender and use a trusted transfer link.

| Expected path inside `$DATA` | What it provides |
|---|---|
| `pan_cancer_atlas_release.h5ad` | Complete curated AnnData including stored expression in X |
| `atlas_cache/cells.parquet` | Cell annotations, row IDs and UMAP coordinates |
| `atlas_cache/genes.parquet` | Feature names, column IDs and available source flags |
| `atlas_cache/studies.parquet` and `atlas_cache/samples.parquet` | Cached study and sample summaries |
| `atlas_cache/manifest.json` | Dimensions and embeddings |
| `sample_metadata_final.tsv` | Clinical, technical, publication and source information linked by Sample_uid |
| `DATA_README.md` and `SHA256SUMS.txt` | Release notes and per-file digests |

**Keep this set together.** The row and gene positions in the cache must correspond to this exact H5AD. The app uses your local path and reads the existing cache directly. Normal installation does not rebuild or rewrite it.

## 2. Install the Explorer once

Use a site-supported **Python 3.12** environment with venv and pip. Install on an approved machine with access to a package index and a software directory shared with your compute node. Retain the same Python module when starting a job. For offline systems ask your support team for the local package mirror or compatible wheel directory.

If you received the matching source ZIP, extract it and enter its `PanCancer-Atlas-Explorer` directory. Otherwise use a new directory for the Git clone.

```bash
git clone https://github.com/aryamaanbose/PanCancer-Atlas-Explorer.git
cd PanCancer-Atlas-Explorer
PYTHON=python3.12 bash install.sh
```

If your Python 3.12 executable is named `python3`, use `PYTHON=python3 bash install.sh`. Look for **Explorer dependencies OK**. Installation creates a local `.venv`. You do not need to activate it manually. Do not copy a virtual environment from a different cluster.

To check the extracted data without opening the browser, run this in the code directory. Re-export `DATA` if you have opened a new terminal or job.

```bash
export DATA=/absolute/project/path/PanCancer-Atlas-Data
.venv/bin/python release.py check "$DATA"
```

Expect **6,743,204 cells × 41,843 genes** for this release. The quick check reads file structure and the sample table. For a full index and UMAP comparison run `.venv/bin/python release.py validate "$DATA"` on a compute node. This is separate from the file checksums.

## 3. Launch on a compute node

On Helios, request a CPU allocation through your usual cluster workflow. Use **one** of the following routes. The provided Slurm template requests 4 CPUs, 24 GiB and two hours as starting estimates. Adjust to your allocation and local policy. No Helios account name, partition or host is assumed. Keep the web process off the login node.

### Interactive allocation

From the terminal **inside your allocated compute node**, enter the installed repository and supply the extracted data directory.

```bash
cd /absolute/path/to/PanCancer-Atlas-Explorer
export DATA=/absolute/project/path/PanCancer-Atlas-Data
bash launch.sh "$DATA" 8501
```

Keep the terminal running. The launcher prints the compute hostname and port. For an approved workstation installation the same command works locally.

### Slurm job

From the repository directory submit a job. Supply the account, partition or quality-of-service flags required at your site before `launch.slurm`.

```bash
export DATA=/absolute/project/path/PanCancer-Atlas-Data
sbatch launch.slurm "$DATA" 8501
squeue -u "$USER"
```

When the job starts, replace `JOB_ID` with the number printed by sbatch and read `tail -f atlas_app_JOB_ID.log`. Use the node and port printed there. No additional nested allocation is required. A queued job has no running web server.

## 4. Open the app and finish the session

**On a workstation** open [http://127.0.0.1:8501](http://127.0.0.1:8501). **On an HPC cluster** use your institution's approved compute-node forwarding method. In a remote development session attached to the allocated node, forward port 8501 in the Ports panel and use the local address it provides. Keep the forwarded port private.

If SSH to the allocated node through a login host is permitted, open another terminal on **your laptop**. Substitute the actual names. Keep this command running.

```bash
ssh -N -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:8501:127.0.0.1:8501 \
  -J USER@LOGIN_HOST USER@COMPUTE_HOST
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501). The final SSH destination must be the assigned compute node for this example. If compute-node SSH is restricted, use the cluster's supported private forwarding service. The app binds to loopback and has no built-in login. Loopback alone does not isolate other users of a shared machine. Use an approved access-controlled session for restricted data. Do not expose this port publicly.

**First check** — choose **Reset cohort**. Confirm the atlas dimensions on Overview, open **Study Explorer → Compare**, and confirm that the linked ID count is plausible for the supplied release. Select a study and use **Use these studies in Atlas Analysis**. Verify that the sidebar count changes and a paired UMAP appears. Reset the cohort to return to all cells.

**Finish** — stop the interactive server and SSH tunnel with Ctrl+C. End the interactive allocation through your portal or scheduler. For a submitted job run `scancel JOB_ID` and confirm it has left the queue. Closing a browser tab alone leaves the allocation running.

## 5. Explore a research question

### Which studies are suitable for a comparison?

1. Start with **Study Explorer → Compare**. All studies within the current sidebar cohort are included. Search for an accession, tissue, clinical term, assay, author, sample ID or evidence text. A search matches **whole studies**. The catalogue shows a preview of up to three values in each descriptor. Use **All fields** for complete records.
2. Compare cells, sample IDs and patient IDs. The chart displays up to 20 studies ranked by cell count. Download the comparison table to see all selected studies. Check whether one study or donor dominates. A patient can contribute to multiple categories. Cell percentages are descriptive.
3. Inspect **Clinical** for primary and sampled sites, histology, stage, treatment and procedure. Inspect **Methods** for assay, chemistry, cells versus nuclei, preservation, enrichment, platform and genome build where reported. Stage and grade can appear in the same mined field. Confirm the original wording.
4. In **Publications**, follow recognised DOI, PubMed or accession links. In **Evidence** compare annotation confidence, evidence, match method and review flags. **Sample record** shows individual source quotes and the nonblank fields for one sample. TSV values are retained separately from the curated atlas annotations.
5. To analyse whole studies, use **Use these studies in Atlas Analysis**. To restrict to matching samples, choose a field in **Clinical**, **Methods** or **Evidence**, limit the sample table to the values of interest, then click **Use these sample IDs in Atlas Analysis**. Other global filters remain active. Review the matching-cell count.

The recovered study is used when available. An **Atlas ·** prefix indicates a fallback to the original atlas label. A sample TSV link establishes an ID match only. Coverage uses known sample IDs including those without a match. Cells without an ID stay in the cell counts and cannot be assigned to a sample. **NA** means no label. **not_stated** means that the source was examined and did not specify the value.

### Where were the cells collected?

Use **Overview** to group by physical sampling site and colour by sample type. Switch between cells and sample IDs. In **Atlas Analysis → UMAP** choose original organ and physical sampling site together. The panels share the same cells and zoom. Each has a separate legend. Add sample identifiers, histology, labels and review status to the hover selection.

For a metastatic cohort use **site_sample_type = metastasis**. A mismatch between original organ and sampling site can arise from a naming convention, as with Bile Duct and Liver. Check **site_status**, evidence, enrichment and treatment. The sample-type labels for **GSE152048** have a pending review concerning metastases and recurrences.

### How do cell populations or markers differ?

- The sidebar defines the global cohort. Values within a field use OR. Different fields use AND. Empty selections impose no restriction. Mined fields appear only when present in the sample file. Numeric QC limits use stored units. Consult the corresponding QC availability flags.
- **Metadata Explorer** shows the atlas-wide dictionary, informative coverage by cell and the observed refined L0–L5 hierarchy. Use refined_cell_type for the final label. This reference page remains atlas-wide.
- **Composition** and **Cross-tabs** use all filtered cells. Group by sample type and colour by refined lineage. Switch between counts and row or column percentages. Examine enriched and whole-tissue samples separately.
- **Gene expression** reads up to five features together. Inspect the source availability columns before comparing studies. Bracketed numbers identify zero-based feature columns. The point map, violin, and group summary use displayed cells. Detection means stored X above zero. A missing feature can look like zero. The common expression scale has not been independently verified.
- **UMAP** and expression use a reproducible hash ordering of row ID and seed up to the chosen display limit. The sample is unstratified and may omit rare populations. Lower the cell limit for faster interaction. A sparse matrix stored by cell may still require extensive reads.

## 6. Continue in Python or R

| Output | Scope |
|---|---|
| Study and comparison CSVs | Selected studies or visible sample records, depending on the table |
| UMAP coordinates and expression CSV | Displayed cells only |
| Composition and cross-tabs | All cells passing the global cohort filters |
| Metadata CSV or Parquet | Up to the chosen row cap, sampled with seed 42 when exceeded |
| Interactive H5AD | All matching cells up to the chosen cap, otherwise sampled with seed 42. Maximum 20,000 cells and 30 million stored entries. All or selected genes, curated obs, var, X and X_umap. UCE is omitted |
| Full analysis | Use the original H5AD in the extracted data folder for all cells and features. No browser sampling applies |

**Downloads** displays the exact cell count before building a subset. The sampled H5AD uses its own seed and cap. It can differ from the current plot. Save filter settings, selected features, study table, data checksums and software revision. Rich TSV-only fields can be joined using Sample_uid. Exported tables and interactive HTML may contain sensitive records.

From the code directory, set `DATA` as above. To inspect a small exported H5AD without loading the full atlas, place the subset in your private working folder and run the following with the Explorer environment.

```python
import os
from pathlib import Path
import anndata as ad
import pandas as pd

data = Path(os.environ["DATA"])
a = ad.read_h5ad("atlas_subset.h5ad")
meta = pd.read_csv(data / "sample_metadata_final.tsv", sep="\\t",
                   dtype=str, keep_default_na=False)
meta = meta[~meta.Sample_uid.str.strip().str.lower().isin(
    ["", "na", "nan", "none", "unknown", "not_stated", "null"]
)].drop_duplicates()
a.obs = a.obs.join(meta.set_index("Sample_uid").add_prefix("mined_"),
                   on="Sample_uid", how="left", validate="many_to_one")
print(a.shape, a.obs["refined_cell_type"].value_counts().head())
```

For a full-size analysis, choose a suitably provisioned compute job. Even backed AnnData reads can load large embeddings and annotations. To inspect dimensions cheaply, use `h5py.File(path, "r")` and read `f["X"].attrs["shape"]`. For a small subset in R, use `zellkonverter::readH5AD("atlas_subset.h5ad")` in an environment with that package installed. Account for repeated samples and donor structure in downstream inference.

## 7. Container options

### Docker on a permitted workstation or server

From the matching source checkout build the container locally. The data directory is mounted read-only. The Compose port is published on localhost.

```bash
export ATLAS_DATA_DIR=/absolute/project/path/PanCancer-Atlas-Data
docker compose up --build
```

Open [the local app](http://127.0.0.1:8501) and stop with `docker compose down`. For a registry build, use the commit tag from a successful GitHub Actions build. The mutable latest tag can point to an older version.

### Apptainer on a compatible HPC system

Use only where the runtime is supported. Substitute the published commit tag. A successful image pull alone does not test execution.

```bash
export ATLAS_DATA_DIR=/absolute/project/path/PanCancer-Atlas-Data
apptainer pull atlas.sif docker://ghcr.io/aryamaanbose/pancancer-atlas-explorer:COMMIT_SHA
apptainer exec --cleanenv atlas.sif python --version
apptainer exec --cleanenv --pwd /app --bind "$ATLAS_DATA_DIR:/atlas_data:ro" \
  atlas.sif python -m streamlit run /app/app.py \
  --server.address=127.0.0.1 --server.port=8501 --server.headless=true
```

If execution fails while creating a user namespace, use the Python setup in section 2 or contact the HPC support team. Leave host security settings unchanged. Native Python is the recommended starting point on Helios.

## 8. Troubleshooting

| Symptom | Action |
|---|---|
| File missing or dimension mismatch | Point the launcher to the directory containing the H5AD, TSV and atlas_cache folder. Recheck digests. Avoid mixing different releases. |
| No assigned samples or no linked IDs | Reset the cohort. Check Sample_uid and the final TSV. Duplicate conflicting sample IDs must be reconciled before analysis. |
| Older app still visible | Check the launch directory and port. Stop the old process and start this checkout. Rebuild the container or use the matching commit tag. |
| No available port | Choose 8502 in the launch command and update the remote end of the tunnel. |
| WebSocket origin or host rejected | Use approved forwarding to localhost or contact the portal administrator for the correct proxy configuration. Keep origin and XSRF protections enabled. |
| Slow or memory-limited session | Reduce cells, hover fields, panels or exported features. Check the job allocation. UMAPs use the cache. Expression and AnnData exports read the H5AD. |
| Missing Python dependency | Reload the original Python 3.12 module and run the installer in a fresh code directory. Check the local package mirror. |

Report reproducible software issues without research data, internal identifiers or transfer links. For release preparation and checksum verification see [the maintainer guide](MAINTAINERS.md).
