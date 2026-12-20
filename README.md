# PanCancer Atlas Explorer

Explore **6,743,204 cells across 41,843 genes** in a pan-cancer single-cell RNA-seq atlas.

[Open the web app](https://pancancer-atlas-co.streamlit.app/) · [Run the full app](#run-the-full-app) · [Data guide](DATA_README.md)

**Request access** from Aryamaan Bose at [a.bose1@amsterdamumc.nl](mailto:a.bose1@amsterdamumc.nl?subject=PanCancer%20Atlas%20Explorer%20access).

Filter all cells by study, cancer or sampling site. Counts use every matching cell. Paired UMAPs display up to 100,000 cells sampled after filtering. For gene expression and AnnData exports, use the full app.

## Where to start

| I want to… | Go to |
|---|---|
| Compare cells, samples and patients by cancer | **Overview** → Group by **Cancer** → change **Measure** |
| Find a study and check biopsy location, preparation, source quotes or DOI | **Study Explorer** → search by accession or author → **Clinical**, **Methods**, **Sample record** or **Publications** |
| Compare cell-type proportions between studies | **Research cohort → Studies** → select two studies. In **Atlas Analysis → Composition**, group by study, colour by **Refined L3** and choose **Row percentages** |
| Compare primary tumour sites with collection sites | **Atlas Analysis → Cross-tabs** → **Primary site** × **Physical sampling site** |
| View the same cells by cell type and study | **Atlas Analysis → UMAP** → **Colour panels** |
| Understand the refined L0–L5 hierarchy | **Metadata Explorer** → **Load hierarchy with cell counts** |

Open **Tutorial** for worked examples and shortcuts to each view.

## Run the full app

Place the SURFfilesender ZIP and its checksum in a private project folder accessible from your compute node. Allow about 160 GiB for both the ZIP and extracted files. Run the following from that folder and stop if a checksum fails.

```bash
umask 077
sha256sum -c PanCancer-Atlas-Data.zip.sha256
mkdir atlas-data && unzip PanCancer-Atlas-Data.zip -d atlas-data
(cd atlas-data && sha256sum -c SHA256SUMS.txt)
git clone https://github.com/aryamaanbose/PanCancer-Atlas-Explorer.git
cd PanCancer-Atlas-Explorer
```

Keep `atlas-data/` beside the repository. It contains the ready-to-use cache, sample metadata and the full `pan_cancer_atlas_release.h5ad` for independent analysis.

On an interactive compute node with Python 3.12, install once and launch.

```bash
PYTHON=python3.12 bash install.sh
bash launch.sh ../atlas-data 8501
```

On **Snellius OnDemand**, replace the launch command with `ATLAS_SNELLIUS_ONDEMAND=1 bash launch.sh ../atlas-data 8501`. Open the private preview for port **8501** or [localhost](http://127.0.0.1:8501) in a browser on the compute node.

<details>
<summary>Optional SSH tunnel or Docker</summary>

If permitted, run this on your laptop and open [localhost](http://127.0.0.1:8501).

```bash
ssh -N -J USER@LOGIN_HOST -L 127.0.0.1:8501:127.0.0.1:8501 USER@COMPUTE_HOST
```

For Docker, run from the cloned repository instead of installing Python.

```bash
export ATLAS_DATA_DIR="$PWD/../atlas-data"
docker compose up --build
```

</details>

[Hosting the web app](WEB.md) · [Preparing a release](MAINTAINERS.md)
