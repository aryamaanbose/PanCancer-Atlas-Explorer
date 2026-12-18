"""Sample linkage, atlas queries and searchable study provenance."""

import os
import threading
from contextlib import nullcontext

_QUERY_SLOT = threading.Lock()
from pathlib import Path

import duckdb
import pandas as pd

UNKNOWN = {
    "",
    "na",
    "n/a",
    "nan",
    "none",
    "<na>",
    "null",
    "unknown",
    "not_stated",
    "not stated",
    "unreported",
}
# Only discrete descriptors are offered as plot groups. Full texts stay in the sample browser.
PLOT_FIELDS = {
    "disease_stage": "Reported stage / grade",
    "treatment_detail": "Treatment detail",
    "procedure": "Procedure",
    "clinical_label": "Clinical label",
    "chemistry_version": "Chemistry",
    "tissue_preservation": "Preservation",
    "reference_genome": "Reference genome",
    "geo_sequencer": "Sequencer",
    "geo_platform": "GEO platform",
    "geo_library_strategy": "Library strategy",
    "geo_library_source": "Library source",
    "geo_library_selection": "Library selection",
    "evidence_level": "Evidence level",
    "label_source": "Label source",
    "organ_mismatch": "Organ mismatch",
    "sampling_site_detail": "Sampling site detail",
    "assay": "Assay",
    "cells_or_nuclei": "Input material",
    "multiplexing": "Multiplexing",
    "histology": "Histology",
    "cell_enrichment": "Enrichment",
    "tissue_region": "Tissue region",
    "sample_type": "Sample type",
    "sampling_site": "Sampling site",
    "primary_site": "Primary site",
    "treatment_status": "Treatment status",
    "paper_citation": "Publication",
}
LABELS = {
    "study_key": "Study (recovered or atlas)",
    "sample_link": "Sample metadata link",
    **{"mined_" + c: "Mined · " + v for c, v in PLOT_FIELDS.items()},
}


def valid(s):
    return s.notna() & ~s.astype("string").str.strip().str.lower().isin(UNKNOWN)


def load_samples(path):
    if not Path(path).is_file():
        return pd.DataFrame(columns=["Sample_uid"])
    frame = pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)
    if "Sample_uid" not in frame:
        raise ValueError("Expected Sample_uid in sample_metadata_final.tsv")
    frame = frame[valid(frame.Sample_uid)].drop_duplicates().copy()
    if frame.Sample_uid.duplicated().any():
        raise ValueError(
            "Conflicting Sample_uid rows in the final TSV. Reconcile them before joining. No cells were duplicated."
        )
    return frame


def identifier(field):
    return '"' + field.replace('"', '""') + '"'


def known(col):
    missing = ",".join("'" + v + "'" for v in sorted(UNKNOWN))
    return f"CASE WHEN lower(trim(CAST({col} AS VARCHAR))) NOT IN ({missing}) THEN CAST({col} AS VARCHAR) END"


def execute(cache, evidence, sql, params=()):
    # Never expand the TSV into a 6.7M-row pandas table. Project only needed fields.
    online = os.getenv("ATLAS_METADATA_ONLY") == "1"
    with (_QUERY_SLOT if online else nullcontext()), duckdb.connect() as db:
        db.execute("SET memory_limit='320MB'" if online else "SET memory_limit='4GB'")
        db.execute(
            "SET threads="
            + ("1" if online else str(max(1, min(4, int(os.getenv("SLURM_CPUS_PER_TASK", "4"))))))
        )
        if not online:
            db.read_parquet(str(Path(cache) / "genes.parquet")).create_view("genes")
        db.read_parquet(str(Path(cache) / "cells.parquet")).create_view("raw_cells")
        extras = [
            f"coalesce({known('c.original_study')}, 'Atlas · ' || {known('c.Study')}, 'Unassigned') AS study_key"
        ]
        join = ""
        if (
            "mined_" in sql
            or "sample_link" in sql
            or sql.lower().startswith("describe cells")
        ):
            data = evidence[
                ["Sample_uid"] + [f for f in PLOT_FIELDS if f in evidence]
            ].copy()
            db.register("links", data)
            join = " LEFT JOIN links AS e ON c.Sample_uid = e.Sample_uid"
            extras.append(
                f"CASE WHEN {known('c.Sample_uid')} IS NULL THEN 'No sample ID' WHEN e.Sample_uid IS NULL THEN 'No TSV match' ELSE 'Linked' END AS sample_link"
            )
            for k in data.columns[1:]:
                extras.append(
                    f"CAST(e.{identifier(k)} AS VARCHAR) AS {identifier('mined_' + k)}"
                )
        db.execute(
            "CREATE VIEW cells AS SELECT c.*, "
            + ", ".join(extras)
            + " FROM raw_cells c"
            + join
        )
        return db.execute(sql, params).fetchdf()


def display_value(v):
    if pd.isna(v) or str(v).strip().lower() in ("", "na", "n/a", "null", "nan", "<na>"):
        return "No label"
    if str(v).strip().lower() in ("not_stated", "not stated"):
        return "Source silent"
    return str(v)
