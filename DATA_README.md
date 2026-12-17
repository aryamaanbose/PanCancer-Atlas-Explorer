# PanCancer Atlas · controlled research data

This release is for authorised collaborators. Store it on approved storage. Do not upload the files, sample evidence or derived exports to a public repository. Follow the agreed data access terms for sharing and publication.

## First use

1. Extract this ZIP64 archive into an empty folder. From that folder run `sha256sum -c SHA256SUMS.txt` on Linux or `shasum -a 256 -c SHA256SUMS.txt` on macOS. Every file should pass. Obtain a fresh copy if verification fails.
2. Follow the [Explorer tutorial](https://github.com/aryamaanbose/PanCancer-Atlas-Explorer#readme) or the README in the matching code ZIP. Keep this data folder outside the code directory.
3. From the installed code folder, run `bash launch.sh /absolute/path/to/PanCancer-Atlas-Data 8501` on an allocated compute node. Use approved port forwarding and open [the local app](http://127.0.0.1:8501).

## What the release contains

- `pan_cancer_atlas_release.h5ad` is the complete release for analysis, expected to contain 6,743,204 cells and 41,843 features. X preserves stored expression. Its scale has not been independently verified. Source availability flags in var help distinguish features that were measured. A zero alone cannot answer that question.
- `atlas_cache/` contains cell, gene, study and sample Parquet tables and a manifest. Zero-based row_id and gene_id refer to the matrix order in this exact H5AD. Keep the files together. Do not mix caches across releases.
- `sample_metadata_final.tsv` contains reconciled study evidence, keyed by Sample_uid. Preserve literal NA and not_stated values. Some cells lack a sample ID. Keep unmatched records in the denominator when estimating sample annotation coverage.
- `SHA256SUMS.txt` covers the data files and this guide. Record its digest and the software commit or release alongside your analysis.

## Interpretation

Use refined_l0 through refined_l5 for the cell-type hierarchy and refined_cell_type for the final label. Study is the atlas label. original_study records recovered provenance. IDs may overlap across categories. Patient identifiers do not establish independence across studies. Compare independent biological units before drawing conclusions.

Distinguish original Organ, primary tumour site and physical sampling site. For metastases use site_sample_type and check the original evidence. Organ differences can reflect naming, for example Bile Duct versus Liver. GSE152048 has a pending sample-type review. NA means no label. not_stated means the source did not specify the value. Review sample matching, label confidence and review flags separately. Mined text can be inconsistent across sources. Check the originating publications and their terms before reuse.

The browser uses bounded reads. Loading the entire file, even some backed readers that load large embeddings, can exceed an interactive memory allocation. Begin with a small exported subset when developing an analysis.
