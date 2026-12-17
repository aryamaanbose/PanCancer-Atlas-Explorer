# PanCancer Atlas Explorer

Explore **6,743,204 cells across 41,843 genes** from multiple cancer studies. The **SURFfilesender ZIP contains the full atlas** (`pan_cancer_atlas_release.h5ad`, about 70 GiB). You can use it directly for your own analysis in Python or R. GitHub provides the browser and launch scripts.

## 1. Download and unpack the data

Download `PanCancer-Atlas-Data.zip` and its `.sha256` file from SURFfilesender. Transfer both to a private project folder on the cluster that your compute node can access. Allow about **160 GiB** for the ZIP and extracted files. Replace `/path/to/project` below with that folder.

```bash
cd /path/to/project
umask 077
sha256sum -c PanCancer-Atlas-Data.zip.sha256
```

Once the ZIP reports **OK**, extract it into a new folder with a ZIP64-compatible unzip tool.

```bash
mkdir atlas-data && unzip PanCancer-Atlas-Data.zip -d atlas-data
(cd atlas-data && sha256sum -c SHA256SUMS.txt)
```

Check that every file reports **OK**. Keep the H5AD, `sample_metadata_final.tsv` and `atlas_cache/` together inside `atlas-data/`. The cache is ready to use.

## 2. Get the app

From the same project folder, clone the repository once.

```bash
git clone https://github.com/aryamaanbose/PanCancer-Atlas-Explorer.git
cd PanCancer-Atlas-Explorer
```

Keep `atlas-data/` beside `PanCancer-Atlas-Explorer/`. To update an existing clone, run `git pull --ff-only` inside it.

## 3. Start on a compute node

Open an interactive CPU session and load **Python 3.12**. Run the installer once, then use the launcher each time. [Docker](#docker-option) is optional.

```bash
cd /path/to/project/PanCancer-Atlas-Explorer
PYTHON=python3.12 bash install.sh
bash launch.sh ../atlas-data 8501
```

Keep the app running and privately forward port **8501** from the compute node. If SSH via the login host is permitted, run this **on your laptop** using the compute hostname printed by the launcher.

```bash
ssh -N -J USER@LOGIN_HOST -L 127.0.0.1:8501:127.0.0.1:8501 USER@COMPUTE_HOST
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501). When finished, press Ctrl+C in both terminals and end your allocation.

## What can I explore?

| Question | Where to look |
|---|---|
| Which cancers and tissues are represented? | **Overview** compares cell, sample, patient and study counts. |
| Which studies suit my analysis? | **Study Explorer** lets you search publications and accessions, compare primary and sampled sites, and review histology, treatment, assays, sequencing chemistry and source evidence where available. |
| How do cell populations differ? | **Atlas Analysis** shows linked UMAPs, cell composition, cross-tabs and gene expression for your selected cohort. |
| How are cells annotated? | **Metadata Explorer** shows the refined L0–L5 hierarchy, field definitions and coverage. |

**App downloads** include metadata, UMAP coordinates, expression tables and AnnData subsets with all or selected genes. UMAP and expression CSVs use the displayed cells. AnnData exports sample cohorts above your chosen cell limit, with a maximum of 20,000 cells and 30 million stored entries. For all cells, use the full H5AD from the ZIP.

See the [data guide](DATA_README.md) for expression scale, gene availability and annotation caveats.

## Docker option

Where Docker is permitted, run this from the cloned repository. Compose builds the app and mounts the extracted data read-only.

```bash
cd /path/to/project/PanCancer-Atlas-Explorer
export ATLAS_DATA_DIR="$PWD/../atlas-data"
docker compose up --build
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501), using the same private forwarding step if running remotely. Stop with `docker compose down`.

[Preparing a release for collaborators](MAINTAINERS.md)
