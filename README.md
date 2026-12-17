# PanCancer Atlas Explorer

Interactive single-cell atlas research portal. Code and research data are distributed separately. Do not commit research data or credentials.

## Run locally with Docker

Install Docker and Compose. Set `ATLAS_DATA_DIR` to an absolute directory containing `pan_cancer_atlas_release.h5ad`, `sample_metadata_final.tsv`, and `atlas_cache/` (cells.parquet, genes.parquet, manifest.json, studies.parquet, samples.parquet). The cache must match the H5AD row and gene order. Data are mounted read-only.

```sh
export ATLAS_DATA_DIR=/absolute/path/to/atlas_data
docker compose up --build
```

Open http://localhost:8501. Compose binds only to localhost; this is not an authenticated public deployment. Stop with `docker compose down`.

## Registry

The GitHub Actions workflow builds and pushes to GHCR on main. Verify package visibility is private and grant collaborators access separately. For an existing image, authenticate to GHCR and run `docker pull ghcr.io/OWNER/REPOSITORY:latest` (lowercase name), then `docker run --rm -p 127.0.0.1:8501:8501 -v "$ATLAS_DATA_DIR:/atlas_data:ro" ghcr.io/OWNER/REPOSITORY:latest`.

## Scientific limitations

Expression values are preserved on the stored scale, which is not independently verified. Gene availability differs by source. Metadata annotations may be incomplete. Interactive exports are bounded and may sample cells. Do not treat cells as independent biological replicates. Larger exports and authenticated hosting are not included.

## Cache regeneration

`python build_atlas_cache.py --source /path/to/pan_cancer_atlas_release.h5ad --out /path/to/atlas_cache` on a suitably provisioned machine. No regeneration is needed for UI-only changes.
