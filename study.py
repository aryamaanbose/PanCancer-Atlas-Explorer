import re
from urllib.parse import quote

import pandas as pd
import plotly.express as px
import streamlit as st

from cohort import display_value, identifier, known, valid

GROUPS = {
    "Clinical & anatomical": "primary_site sampling_site sampling_site_detail sample_type tissue_region cell_enrichment histology disease_stage procedure treatment_status treatment_detail clinical_label patient_id inferred_site inferred_label atlas_Organ atlas_Tissue atlas_Cancer",
    "Experimental methods": "assay chemistry_version cells_or_nuclei tissue_preservation dissociation multiplexing processing_pipeline reference_genome qc_thresholds sequencer_in_protocol geo_sequencer geo_platform geo_library_strategy geo_library_source geo_library_selection geo_molecule technical_label geo_submission_date",
    "Publications & accessions": "original_study Study Sample_uid Sample GSM biosample sra paper_pmid paper_doi paper_citation pmid",
    "Evidence & review": "status review_reason confidence evidence_level label_source site_quote clinical_quote technical_quote site_quote_verified clinical_quote_verified technical_quote_verified atlas_check tissue_check sequencer_check organ_mismatch metadata_match_method metadata_match_confidence metadata_review_required metadata_source_sample_uid secondary_metadata_uid p_primary_site p_sampling_site p_sampling_site_detail p_sample_type p_cell_enrichment p_histology p_treatment_status p_quote p_quote_verified p_confidence p_status paper_text",
}


def first_values(col):
    vals = col[valid(col)].astype(str).drop_duplicates().tolist()
    return (
        ", ".join(vals[:3]) + (" +" + str(len(vals) - 3) if len(vals) > 3 else "")
        if vals
        else "—"
    )


def links(c, val):
    """Return outbound links only for recognised public identifiers."""
    v = str(val).strip()
    if c.lower().endswith("doi"):
        doi = re.sub(r"^(?:https?://(?:dx\.)?doi.org/|doi:\s*)", "", v, flags=re.I)
        if re.fullmatch(r"10\.\d{4,9}/[^\s]+", doi):
            return "https://doi.org/" + quote(doi, safe="/")
    if c.lower().endswith("pmid") and re.fullmatch(r"\d{5,9}", v):
        return f"https://pubmed.ncbi.nlm.nih.gov/{v}/"
    if re.fullmatch(r"GS[EM]\d+", v):
        return "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=" + v
    if re.fullmatch(r"E-MTAB-\d+", v):
        return "https://www.ebi.ac.uk/biostudies/arrayexpress/studies/" + v
    return None


def records(grouped, evidence):
    ids = grouped.loc[
        valid(grouped.Sample_uid), ["study_key", "Sample_uid", "cells"]
    ].copy()
    ids["Sample_uid"] = ids.Sample_uid.astype(str)
    ids = ids.groupby(["study_key", "Sample_uid"], as_index=False).cells.sum()
    return ids.merge(
        evidence,
        how="left",
        on="Sample_uid",
        validate="many_to_one",
        indicator="link",
        suffixes=("", "_tsv"),
    )


def study_hits(catalogue, rows, term):
    if not term.strip():
        return catalogue.study_key.tolist()

    def hits(frame):
        return (
            frame.astype(str)
            .apply(
                lambda col: col.str.contains(
                    term.strip(), case=False, regex=False, na=False
                )
            )
            .any(axis=1)
        )

    return catalogue.loc[
        hits(catalogue) | catalogue.study_key.isin(rows.loc[hits(rows), "study_key"]),
        "study_key",
    ].tolist()


def coverage(frame, cols):
    return pd.DataFrame(
        [
            {
                "Field": k,
                "Informative IDs": int(valid(frame[k]).sum()),
                "All sample IDs": len(frame),
                "Coverage (%)": round(100 * valid(frame[k]).mean(), 1),
            }
            for k in cols
        ]
    )


def apply_studies(keys):
    st.session_state["studies_scope"] = keys
    st.session_state["study_search"] = ""
    st.session_state["inspect_keys"] = []
    st.session_state["nav"] = "Atlas Analysis"


def show_studies(Q, table, evidence, chart, fields):
    st.subheader("Study Explorer")
    st.caption(
        "Start with all studies in your current cohort. Search by study, accession, sample, cancer, protocol, author or a phrase from the source."
    )
    if evidence.empty:
        st.warning(
            "No sample TSV loaded. Atlas summaries are still available. Check ATLAS_SAMPLE_METADATA."
        )
    counts = Q(
        f"""SELECT study_key, count(*) AS cells, count(DISTINCT {known("Sample_uid")}) AS samples,
        count(DISTINCT {known("Patient_uid")}) AS patients, count(*) FILTER (WHERE {known("Sample_uid")} IS NULL) AS no_id
        FROM cells""",
        " GROUP BY study_key ORDER BY cells DESC",
    )
    core = [
        c
        for c in [
            "Study",
            "original_study",
            "Cancer",
            "Subtype",
            "Organ",
            "Tissue",
            "site_tissue_region",
            "source_dataset",
            "geo_sample_accession",
            "metadata_match_method",
            "site_primary_site",
            "site_sampling_site",
            "site_sample_type",
            "site_histology",
            "site_treatment_status",
            "site_status",
            "site_confidence",
            "site_cell_enrichment",
            "assay",
            "cells_or_nuclei",
            "metadata_match_confidence",
            "metadata_review_required",
            "histology_review_required",
        ]
        if c in fields
    ]
    # Reduce repeated cell records before handling conflicting sample labels.
    strata = Q(
        "SELECT study_key, Sample_uid, count(*) AS cells, "
        + ",".join(identifier(v) for v in core)
        + " FROM cells",
        " GROUP BY ALL",
    )
    keys = ["study_key", "Sample_uid"]
    if strata.duplicated(keys).any():
        # Fold the small per-sample strata once. Keep conflicting labels and missing IDs.
        merged = {}
        for study, sample, count, *labels in strata.itertuples(index=False, name=None):
            key = (study, None if pd.isna(sample) else sample)
            if key not in merged:
                merged[key] = [0, [set() for _ in core]]
            merged[key][0] += count
            for bucket, value in zip(merged[key][1], labels):
                if pd.notna(value):
                    bucket.add(str(value))
        strata = pd.DataFrame(
            [[*key, total, *(" | ".join(sorted(bucket)) or None for bucket in buckets)]
             for key, (total, buckets) in merged.items()],
            columns=keys + ["cells"] + core,
        )
    grouped = strata.rename(columns={field: "atlas__" + field for field in core})
    joined = records(grouped, evidence)
    atlas_cols = [
        "atlas__" + c
        for c in ("Study", "Cancer", "site_sampling_site", "site_sample_type", "assay")
        if c in core
    ]
    extras = [
        k
        for k in [
            "paper_citation",
            "chemistry_version",
            "cells_or_nuclei",
            "disease_stage",
            "treatment_status",
        ]
        if k in joined
    ]
    cat = counts.join(
        grouped.groupby("study_key")[atlas_cols].agg(first_values), on="study_key"
    )
    if extras:
        cat = cat.join(
            joined.groupby("study_key")[extras].agg(first_values), on="study_key"
        )
    cat = cat.rename(
        columns={
            "atlas__Study": "Atlas study",
            "atlas__Cancer": "Cancer",
            "atlas__site_sampling_site": "Sampled site",
            "atlas__site_sample_type": "Sample type",
            "atlas__assay": "Assay",
            "no_id": "Cells without sample ID",
        }
    )
    full = grouped.merge(
        joined.drop(columns="cells"), on=["study_key", "Sample_uid"], how="left"
    )
    term = st.text_input(
        "Search all study and sample fields",
        key="study_search",
        placeholder="Try a GSE ID, a histology, 10x, a drug or a paper author",
    )
    hits = study_hits(cat, full, term)
    if not hits:
        st.info("No studies matched. Clear the search or widen the sidebar filters.")
        return
    choices = st.multiselect(
        "Inspect studies · empty keeps every search result", hits, key="inspect_keys"
    )
    keys = choices or hits
    selected = cat[cat.study_key.isin(keys)]
    s = grouped[grouped.study_key.isin(keys)]
    e = joined[joined.study_key.isin(keys)].copy()
    e["link"] = e.link.map(
        {"both": "Linked", "left_only": "No TSV match", "right_only": "Unused"}
    ).astype(str)
    distinct = e.drop_duplicates("Sample_uid")
    size = len(distinct)
    linked = int((distinct.link == "Linked").sum())
    for col, (name, num) in zip(
        st.columns(4),
        [
            ("Studies", len(keys)),
            ("Cells", f"{int(selected.cells.sum()):,}"),
            ("Sample IDs", f"{size:,}"),
            ("Linked IDs", f"{linked:,} / {size:,}"),
        ],
    ):
        col.metric(name, num)
    st.caption(
        "A search keeps whole matching studies within the sidebar cohort. Counts include all matching cells. Samples and patients count known IDs only. Catalogue fields preview up to three values."
    )
    st.button(
        "Use these studies in Atlas Analysis",
        type="primary",
        on_click=apply_studies,
        args=(keys,),
        help="Sets the sidebar studies and retains your other global filters.",
    )
    missing = int(selected["Cells without sample ID"].sum())
    if missing:
        st.info(
            f"{missing:,} cells have no sample ID. These cells remain in cell counts and have no sample-level evidence."
        )
    if any(
        s[k].astype(str).str.contains("GSE152048", case=False, regex=False).any()
        for k in ["study_key", "atlas__Study"]
    ):
        st.warning(
            "GSE152048 has a pending sample-type review. Check reported metastases and recurrences in the source before using primary labels."
        )
    view = st.segmented_control(
        "Study view",
        [
            "Compare",
            "Clinical",
            "Methods",
            "Publications",
            "Evidence",
            "Sample record",
            "All fields",
        ],
        default="Compare",
        required=True,
        key="study_view",
    )
    if view == "Compare":
        st.markdown("#### Studies in this cohort")
        table(
            selected.rename(
                columns={
                    "study_key": "Study",
                    "cells": "Cells",
                    "samples": "Samples",
                    "patients": "Patient IDs",
                }
            ),
            "study_catalogue",
        )
        st.markdown("#### How does the cohort differ between studies?")
        opts = [
            v
            for v in [
                "site_sample_type",
                "site_sampling_site",
                "site_primary_site",
                "site_treatment_status",
                "site_cell_enrichment",
                "Cancer",
                "assay",
                "cells_or_nuclei",
                *(f"refined_l{i}" for i in range(6)),
                "refined_cell_type",
                "site_status",
                "metadata_review_required",
                "mined_chemistry_version",
                "mined_tissue_preservation",
                "mined_reference_genome",
                "mined_disease_stage",
            ]
            if v in fields
        ]
        from portal import LABELS

        a, b, c = st.columns(3)
        field = a.selectbox("Compare by", opts, format_func=lambda x: LABELS.get(x, x))
        unit = b.radio("Count", ["Sample IDs", "Cells", "Patient IDs"], horizontal=True)
        relative = c.checkbox(
            "Within-study percentages",
            value=unit == "Cells",
            disabled=unit != "Cells",
            key="pct_" + unit,
        )
        metric = {
            "Sample IDs": f"count(DISTINCT {known('Sample_uid')})",
            "Patient IDs": f"count(DISTINCT {known('Patient_uid')})",
            "Cells": "count(*)",
        }[unit]
        d = Q(
            f"SELECT study_key,{identifier(field)} AS category,{metric} AS amount FROM cells",
            " GROUP BY 1,2",
        )
        d = d[d.study_key.isin(keys) & (d.amount > 0)].copy()
        if d.empty:
            st.info("No known IDs in this selection. Try Cells.")
            return
        d["category"] = d.category.map(
            lambda v: "No label" if pd.isna(v) else str(v) or "Blank field"
        )
        # Keep ambiguous sample-level values separate. Never sum overlapping ID counts.
        label = "Cells (%)" if relative else unit
        d[label] = (
            100 * d.amount / d.groupby("study_key").amount.transform("sum")
            if relative
            else d.amount
        )
        display = d[d.study_key.isin(selected.study_key.head(20))]
        if display.category.nunique() <= 24:
            fig = px.bar(
                display,
                x=label,
                y="study_key",
                color="category",
                orientation="h",
                barmode="stack" if unit == "Cells" else "group",
                labels={"study_key": "Study", "category": LABELS.get(field, field)},
                height=max(370, 45 * display.study_key.nunique() + 180),
            )
        else:
            pivot = display.pivot_table(
                index="study_key",
                columns="category",
                values=label,
                aggfunc="max",
                fill_value=0,
            )
            fig = px.imshow(
                pivot,
                aspect="auto",
                labels={"color": label, "x": LABELS.get(field, field), "y": "Study"},
                height=max(370, 28 * len(pivot) + 230),
            )
        chart(fig, "study_comparison")
        st.caption(
            "Chart shows up to 20 studies ranked by cells. The table includes every selected study. IDs may occur in several categories. Cell shares use all selected cells within each study."
        )
        with st.expander("Comparison table and CSV"):
            table(d, "study_comparison_counts")
        return
    if not size:
        st.info(
            "These studies have no known sample identifiers. Explore the study comparison using Cells."
        )
        return
    atlas = s.rename(columns={"cells": "atlas_cells"}).drop(columns="atlas_cells")
    report = e.merge(atlas, on=["study_key", "Sample_uid"], validate="one_to_one")
    known_cols = ["study_key", "Sample_uid", "cells", "link"]
    if view == "All fields":
        st.caption(
            "One row per study and sample ID. atlas__ fields come from cells, other descriptors from the reconciled TSV. Blank TSV values can indicate an unmatched ID."
        )
        table(report, "study_samples_all")
        return
    if view == "Sample record":
        selected_id = st.selectbox("Find a sample by ID", sorted(e.Sample_uid.unique()))
        rec = report[report.Sample_uid == selected_id]
        st.caption(
            "Full sample record with original wording. Blank values are hidden. Compare curated fields with source quotes before making a selection."
        )
        for _, row in rec.iterrows():
            st.text(str(row.study_key) + "  ·  " + str(row.link))
            for k in [
                v
                for v in row.index
                if "quote" in v.lower()
                and "verified" not in v.lower()
                and valid(row[[v]]).all()
            ]:
                st.markdown("**" + k.replace("_", " ").title() + "**")
                st.text(str(row[k]))
            for k, v in row.items():
                url = links(k, v)
                if url:
                    st.link_button(str(k) + " · " + str(v)[:80], url)
            table(
                row[row.notna() & row.astype(str).str.strip().ne("")]
                .rename_axis("Field")
                .reset_index(name="Value")
                .astype(str),
                "sample_" + str(_),
            )
        return
    group = {
        "Clinical": "Clinical & anatomical",
        "Methods": "Experimental methods",
        "Publications": "Publications & accessions",
        "Evidence": "Evidence & review",
    }[view]
    core_group = {
        "Clinical": "Cancer Subtype Organ Tissue site_tissue_region site_primary_site site_sampling_site site_sample_type site_histology site_treatment_status site_cell_enrichment",
        "Methods": "assay cells_or_nuclei",
        "Evidence": "site_status site_confidence metadata_match_method metadata_match_confidence metadata_review_required histology_review_required",
        "Publications": "Study original_study source_dataset geo_sample_accession",
    }[view].split()
    cols = [
        k
        for k in dict.fromkeys(
            ["atlas__" + v for v in core_group]
            + GROUPS[group].split()
            + [v for v in e if v.startswith("site_") and v[5:] in GROUPS[group].split()]
        )
        if k in report and k not in known_cols
    ]
    if not cols:
        st.info("No columns for this section in the supplied data. See All fields.")
        return
    if view == "Publications":
        pubs = (
            report[
                [
                    k
                    for k in [
                        "study_key",
                        "paper_citation",
                        "paper_doi",
                        "paper_pmid",
                        "pmid",
                        "site_paper_doi",
                        "site_paper_pmid",
                        "site_paper_citation",
                    ]
                    if k in report
                ]
            ]
            .drop_duplicates()
            .copy()
        )
        config = {}
        for k in list(pubs):
            dest = pubs[k].map(lambda v: links(k, v))
            if dest.notna().any():
                pubs[k + " link"] = dest
                config[k + " link"] = st.column_config.LinkColumn(
                    k, display_text="Open source"
                )
        st.dataframe(pubs, hide_index=True, column_config=config)
        st.caption(
            "Open a paper or study record above. The table below retains individual sample accessions. Sample record includes direct links for recognised GSM IDs."
        )
    if view == "Evidence":
        st.info(
            "Review sample identity and site confidence separately. A mismatch between atlas organ and sampling site can reflect naming differences. Select metastasis using sample type."
        )
    summary = coverage(report.drop_duplicates("Sample_uid"), cols)
    st.caption(
        "Coverage uses all distinct sample IDs here, including unlinked IDs. ‘No label’ means missing. ‘Source silent’ means the field was not stated in the source."
    )
    st.dataframe(
        summary.sort_values("Coverage (%)", ascending=False),
        hide_index=True,
        column_config={
            "Coverage (%)": st.column_config.ProgressColumn(
                "Coverage (%)", min_value=0, max_value=100, format="%.1f%%"
            )
        },
    )
    field = st.selectbox("Inspect sample distribution", cols, key="detail_" + view)
    data = (
        report.drop_duplicates("Sample_uid")[field]
        .map(display_value)
        .value_counts()
        .rename_axis("Value")
        .reset_index(name="Samples")
    )
    if data.Value.str.len().max() < 100 and len(data) <= 60:
        chart(
            px.bar(
                data.head(20),
                x="Samples",
                y="Value",
                orientation="h",
                height=max(320, 32 * min(len(data), 20) + 120),
                title=field + " · up to 20 most frequent values",
            ),
            "study_" + view,
        )
    else:
        st.dataframe(data, hide_index=True)
    values = st.multiselect(
        "Limit this sample table to values",
        data.Value.tolist(),
        key="local_" + view + field,
    )
    rows = (
        report if not values else report[report[field].map(display_value).isin(values)]
    )
    st.caption(
        f"{len(rows):,} study–sample records. Table filters are local. For analysis use the sidebar or apply these sample IDs."
    )

    def set_samples(ids, keys):
        st.session_state["studies_scope"] = keys
        st.session_state["filter_fields"] = list(
            dict.fromkeys(st.session_state.get("filter_fields", []) + ["Sample_uid"])
        )
        st.session_state["filter_Sample_uid"] = ids
        st.session_state["nav"] = "Atlas Analysis"

    st.button(
        "Use these sample IDs in Atlas Analysis",
        on_click=set_samples,
        args=(rows.Sample_uid.unique().tolist(), keys),
        disabled=rows.empty,
    )
    table(rows[known_cols + cols], "study_records_" + view)
