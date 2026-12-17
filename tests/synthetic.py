"""Create only artificial test data. No private files are needed."""

import subprocess
import sys
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix


def create(dest):
    dest.mkdir(parents=True, exist_ok=True)

    def panel(values):
        return np.repeat(values, [7, 5, 4, 3, 2, 1])

    obs = pd.DataFrame(
        {
            "atlas_cell_id": ["Cell" + str(i) for i in range(22)],
            "Study": panel(
                ["Study A", "Study A", "Study B", "Study B", "Study C", "Study D"]
            ),
            "original_study": pd.Categorical(
                panel(
                    ["Original A", "Original A", "Original B", "Original B", None, None]
                )
            ),
            "Sample_uid": pd.Categorical(
                panel(["s001", "s002", "s003", "s004", "s005", None])
            ),
            "Patient_uid": pd.Categorical(panel(["p1", "p1", "p2", "p3", "p4", None])),
            "Organ": panel(["Lung", "Lung", "Brain", "Brain", "Liver", "Lung"]),
            "Cancer": panel(
                ["Group A", "Group A", "Group B", "Group B", "Group C", "Group C"]
            ),
            "site_sample_type": panel(
                ["primary", "metastasis", "primary", "not_stated", "NA", "NA"]
            ),
            "site_sampling_site": panel(
                ["Lung", "Liver", "Brain", "Brain", "NA", "NA"]
            ),
            "site_status": panel(
                ["ok", "needs_review", "ok", "not_stated", "NA", "NA"]
            ),
            "assay": panel(["A", "B", "B", "A", "A", "A"]),
            "refined_cell_type": ["T cell", "B cell"] * 11,
            "refined_l1": ["Lymphoid"] * 22,
            "refined_l3": ["T", "B"] * 11,
            "qc_n_counts": np.arange(22),
            "metadata_review_required": [True, False] * 11,
        },
        index=[f"cell{i}" for i in range(22)],
    )
    var = pd.DataFrame(
        {"present_group_a": [True, True, False, True]},
        index=["gene1", "gene2", "gene3", "gene4"],
    )
    x = csr_matrix(np.arange(88).reshape(22, 4).astype(np.float32) % 7)
    a = ad.AnnData(
        X=x,
        obs=obs,
        var=var,
        obsm={"X_umap": np.random.default_rng(42).normal(size=(22, 2))},
    )
    source = dest / "pan_cancer_atlas_release.h5ad"
    a.write_h5ad(source)
    pd.DataFrame(
        {
            "Sample_uid": ["s001", "s002", "s003", "s004", "unused"],
            "original_study": [
                "Original A",
                "Original A",
                "Original B",
                "Other",
                "Unused",
            ],
            "GSM": ["", "", "", "", ""],
            "sample_type": ["primary", "metastasis", "primary", "not_stated", "NA"],
            "sampling_site": ["Lung", "Liver", "Brain", "Brain", "NA"],
            "chemistry_version": ["V1", "V2", "V1", "NA", "NA"],
            "reference_genome": ["r1", "r2", "r1", "r2", ""],
            "disease_stage": ["I", "IV", "not_stated", "NA", "NA"],
            "paper_doi": ["10.9999/test", "10.9999/test", "", "", ""],
            "paper_citation": ["Synthetic study"] * 5,
            "site_quote": ["Synthetic text", "Sampled site X", "Y", "Z", ""],
            "status": ["ok", "needs_review", "ok", "NA", "NA"],
        }
    ).to_csv(dest / "sample_metadata_final.tsv", sep="\t", index=False)
    subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "build_atlas_cache.py"),
            "--source",
            str(source),
            "--out",
            str(dest / "atlas_cache"),
        ],
        check=True,
    )


if __name__ == "__main__":
    create(Path(sys.argv[1]))
