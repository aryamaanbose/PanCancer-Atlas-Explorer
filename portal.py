import pandas as pd
import streamlit as st

TREE = {
    "Cell identity": {
        "refined_l0": (
            "Refined L0 · Malignancy",
            "Cell",
            "Malignant versus nonmalignant classification.",
        ),
        "refined_l1": ("Refined L1 · Compartment", "Cell", "Broad cellular compartment."),
        "refined_l2": ("Refined L2 · Lineage", "Cell", "Broad cellular lineage."),
        "refined_l3": ("Refined L3 · Major cell type", "Cell", "Major cell population."),
        "refined_l4": ("Refined L4 · Cell subtype", "Cell", "More detailed cellular subtype."),
        "refined_l5": ("Refined L5 · Fine subtype", "Cell", "Finest hierarchical annotation."),
        "refined_cell_type": (
            "Refined cell type · Final label",
            "Cell",
            "Final refined cell-type label; not necessarily identical to L5.",
        ),
    },
    "Cancer and tissue": {
        "Cancer": (
            "Cancer",
            "Sample",
            "Cancer association; does not imply every cell is malignant.",
        ),
        "Subtype": ("Cancer subtype", "Sample", "Original subtype annotation."),
        "Tissue": (
            "Tissue class",
            "Sample",
            "Original normal or tumour tissue designation.",
        ),
        "Organ": (
            "Original organ",
            "Sample",
            "Original atlas organ label; may reflect primary rather than sampling site.",
        ),
    },
    "Anatomical and clinical context": {
        "site_primary_site": (
            "Primary site",
            "Sample",
            "Annotated primary disease site.",
        ),
        "site_sampling_site": (
            "Physical sampling site",
            "Sample",
            "Anatomical site from which tissue was collected.",
        ),
        "site_sample_type": (
            "Sample type",
            "Sample",
            "Primary, metastatic, recurrent or normal context.",
        ),
        "site_histology": (
            "Histology",
            "Sample",
            "Mined histological description; may require review.",
        ),
        "site_treatment_status": (
            "Treatment status",
            "Sample",
            "Reported treatment context, not inferred when absent.",
        ),
        "site_tissue_region": (
            "Tissue region",
            "Sample",
            "Reported region within the tissue.",
        ),
        "site_cell_enrichment": (
            "Cell enrichment",
            "Sample",
            "Reported sorting or enrichment procedure.",
        ),
    },
    "Provenance and identifiers": {
        "Study": ("Atlas study", "Study", "Original atlas study label."),
        "original_study": (
            "Recovered study",
            "Study",
            "Original study identity where recovered.",
        ),
        "source_dataset": ("Source dataset", "Study", "Atlas source collection."),
        "geo_sample_accession": (
            "GEO sample accession",
            "Sample",
            "Recovered GEO sample accession, when available.",
        ),
        "Sample_uid": (
            "Sample identifier",
            "Sample",
            "Atlas sample identifier; missing values are possible.",
        ),
        "Patient_uid": (
            "Patient identifier",
            "Patient",
            "Atlas patient identifier, not necessarily deduplicated across studies.",
        ),
        "atlas_cell_id": ("Cell identifier", "Cell", "Atlas cell identifier."),
    },
    "Experimental information": {
        "assay": ("Assay", "Sample", "Reported sequencing assay."),
        "cells_or_nuclei": ("Cells or nuclei", "Sample", "Reported input material."),
    },
    "Quality control": {
        "qc_n_counts": ("Count total", "Cell", "Stored count QC metric."),
        "qc_n_genes": ("Detected genes", "Cell", "Stored detected-gene QC metric."),
        "qc_pct_mito": (
            "Mitochondrial percentage",
            "Cell",
            "Interpret only where mitochondrial QC is assessable.",
        ),
        "qc_counts_known": ("Counts known", "Cell", "Whether count QC is available."),
        "qc_mito_assessable": (
            "Mitochondrial QC assessable",
            "Cell",
            "Whether mitochondrial QC can be interpreted.",
        ),
        "cnv_status": ("CNV status", "Cell", "Stored copy-number annotation."),
        "cp10k_rescaled": (
            "CP10K rescaled",
            "Cell",
            "Stored rescaling flag; not proof of a common expression scale.",
        ),
    },
    "Annotation evidence": {
        "site_confidence": (
            "Site confidence",
            "Sample",
            "Confidence of mined site annotation.",
        ),
        "site_status": (
            "Site review status",
            "Sample",
            "Status of site annotation review.",
        ),
        "refined_label_source": (
            "Cell label source",
            "Cell",
            "Method or evidence used for refined label.",
        ),
        "metadata_match_method": (
            "Metadata matching method",
            "Sample",
            "Method used to link sample metadata.",
        ),
        "metadata_match_confidence": (
            "Matching confidence",
            "Sample",
            "Confidence of sample identity matching.",
        ),
        "metadata_review_required": (
            "Metadata review required",
            "Sample",
            "Flag for unresolved metadata review.",
        ),
        "histology_review_required": (
            "Histology review required",
            "Sample",
            "Flag for histology reconciliation.",
        ),
    },
}
LABELS = {k: v[0] for g in TREE.values() for k, v in g.items()}
from cohort import LABELS as extra_labels

LABELS.update(extra_labels)
TREE["Linked sample annotations"] = {
    k: (
        v,
        "Sample" if k != "study_key" else "Study",
        {
            "sample_link": "Whether the cell has a sample ID and an exact link to the final TSV. A link alone does not verify the annotation.",
            "study_key": "Recovered study with a fallback to the original atlas label or Unassigned.",
            "mined_disease_stage": "Reported wording may refer to grade or stage. Check the source before harmonising.",
            "mined_organ_mismatch": "Organ names can differ for reasons other than metastasis.",
        }.get(
            k,
            "Sample TSV field "
            + k.removeprefix("mined_")
            + ". Check the source and coverage in Study Explorer.",
        ),
    )
    for k, v in extra_labels.items()
}


def style():
    st.markdown(
        """<style>
 
 [data-testid="stAppViewContainer"]{background:#ffffff;color:#243746}
 [data-testid="stSidebar"]{background:#f6f8fa;border-right:1px solid #e5e9ed}
 .block-container{padding-top:2rem;max-width:1550px}
 h1,h2,h3{letter-spacing:-.025em;color:#203747}
 .atlas-hero{padding:12px 0 20px;margin-bottom:12px;border-bottom:1px solid #e5e9ed}
 .atlas-hero h1{font-size:2rem;margin:0 0 6px;color:#203747;font-weight:650}
 .atlas-hero p{color:#647582;margin:0;font-size:.95rem}
 [data-testid="stMetric"]{border:1px solid #e5e9ed;border-radius:8px;padding:14px;background:white}
 [data-testid="stMetricValue"]{color:#176474}
 [data-testid="stMetricLabel"]{font-weight:500}
 [data-testid="stExpander"]{border-radius:8px;background:white}
 [data-testid="stPlotlyChart"]{padding:4px 0;background:white}
 [data-testid="stSegmentedControl"] button{min-height:40px;font-weight:500;border-radius:6px}
 [data-testid="stTabs"] button{font-weight:500}
 </style>""",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="atlas-hero"><h1>PanCancer Atlas Explorer</h1><p>Explore cellular diversity across human cancers</p></div>',
        unsafe_allow_html=True,
    )


def metadata(query, fields, quote):
    st.header("Metadata Explorer")
    st.caption(
        "Atlas-wide dictionary and coverage. Global filters do not change this reference page."
    )
    term = st.text_input(
        "Find a metadata field", placeholder="e.g. sampling site, malignancy, assay"
    ).lower()
    st.markdown(
        "**Atlas → study → sample → cell** · Patient identifiers link samples where available. The refined L0–L5 labels form a separate cell-identity hierarchy."
    )
    st.info(
        "Coverage is measured across cells, not independent samples. Missing, blank and not_stated values are excluded from informative coverage; QC flags require separate interpretation."
    )
    if st.button("Calculate atlas-wide field coverage"):
        parts = []
        for i, c in enumerate(fields):
            q = quote(c)
            parts.append(
                f"count(*) FILTER (WHERE {q} IS NOT NULL AND lower(trim(CAST({q} AS VARCHAR))) NOT IN ('','na','nan','none','null','not_stated','unknown','not stated')) AS c{i}"
            )
        r = query("SELECT count(*) AS total," + ",".join(parts) + " FROM cells").iloc[0]
        st.session_state["dictionary_coverage"] = {
            c: 100 * float(r[f"c{i}"]) / max(1, float(r.total))
            for i, c in enumerate(fields)
        }
    coverage = st.session_state.get("dictionary_coverage", {})
    known = set()
    rows = []
    for group, items in TREE.items():
        matches = [
            (k, v)
            for k, v in items.items()
            if k in fields and term in (" ".join((k, *v))).lower()
        ]
        known.update(items)
        if not matches:
            continue
        with st.expander(
            f"{group}  ·  {len(matches)} fields",
            expanded=bool(term) or group == "Cell identity",
        ):
            for k, (label, level, desc) in matches:
                st.markdown(f"**{label}** · `{k}` · {level} level")
                st.caption(desc)
                if k in coverage:
                    st.progress(
                        min(1.0, coverage[k] / 100),
                        text=f"{coverage[k]:.1f}% informative cell records",
                    )
                rows.append(
                    dict(
                        field=k,
                        label=label,
                        level=level,
                        definition=desc,
                        coverage_pct=coverage.get(k),
                    )
                )
                if st.checkbox("Show example values", key="dict_" + k):
                    st.dataframe(
                        query(
                            f"SELECT {quote(k)} AS value,count(*) AS cells FROM cells GROUP BY 1 ORDER BY 2 DESC LIMIT 12"
                        ),
                        hide_index=True,
                    )
    for k in fields:
        if k not in known and term in k.lower():
            rows.append(
                dict(
                    field=k,
                    label=k,
                    level="Unclassified",
                    definition="Additional stored field",
                    coverage_pct=coverage.get(k),
                )
            )
    extra = [r for r in rows if r["level"] == "Unclassified"]
    if extra:
        st.dataframe(pd.DataFrame(extra), hide_index=True)
    st.download_button(
        "Download dictionary (current search)",
        pd.DataFrame(rows).to_csv(index=False),
        "metadata_dictionary.csv",
    )
    st.subheader("Explore the actual cell-type hierarchy")
    levels = [
        c
        for c in [
            "refined_l0",
            "refined_l1",
            "refined_l2",
            "refined_l3",
            "refined_l4",
            "refined_l5",
        ]
        if c in fields
    ]
    if levels and st.checkbox("Load hierarchy with cell counts"):
        d = query(
            "SELECT "
            + ",".join(map(quote, levels))
            + ",count(*) AS cells FROM cells GROUP BY ALL"
        )
        d[levels] = d[levels].fillna("(missing)")

        def branch(frame, depth):
            if depth == len(levels):
                return
            for name, sub in frame.groupby(levels[depth], sort=True):
                with (
                    st.expander(f"{name} · {sub.cells.sum():,} cells")
                    if depth == 0
                    else st.container()
                ):
                    if depth:
                        st.markdown(
                            "　" * (depth - 1) + f"↳ **{name}** · {sub.cells.sum():,}"
                        )
                    branch(sub, depth + 1)

        import plotly.express as px

        fig = px.sunburst(d, path=levels, values="cells", color=levels[0])
        fig.update_traces(
            insidetextorientation="radial",
            hovertemplate="%{label}<br>%{value:,} cells<extra></extra>",
        )
        fig.update_layout(height=650, margin=dict(t=10, l=10, r=10, b=10))
        st.plotly_chart(fig, use_container_width=True)
        with st.expander("Expand text hierarchy"):
            branch(d, 0)


def tutorial():
    st.header("Your atlas, step by step")
    st.caption(
        "Choose a workflow. Each guide connects a research question to the controls and output."
    )
    tabs = st.tabs(
        [
            "Start here",
            "Find studies",
            "Compare cells",
            "Explore genes",
            "Export to Scanpy",
        ]
    )
    guides = [
        (
            "Explore the atlas",
            "Overview → Group by Cancer → Cells",
            "See the distribution of cells across cancer datasets.",
            "Counts describe the atlas, not disease prevalence.",
        ),
        (
            "Find the right cohort",
            "Study Explorer → Search study or protocol → Use these studies in Atlas Analysis",
            "Use Compare for denominators, Publications for source links and Sample record for quotes. For a subset, choose a field in Clinical or Methods and apply the sample IDs.",
            "Missing clinical information is not evidence of absence.",
        ),
        (
            "Compare primary and metastatic tissue",
            "Research cohort → Cancer + Sample type → Composition",
            "Group by sample type and colour by refined L3.",
            "Use site_sample_type for metastasis. Organ differences can reflect naming. Check source evidence and sorting protocols before comparing cell fractions.",
        ),
        (
            "Explore a marker",
            "Atlas Analysis → Gene expression → Select CD3D → Load",
            "Compare expression UMAP, violin and dot plot.",
            "Stored scale is unverified; unmeasured genes may appear as zero.",
        ),
        (
            "Continue independently",
            "Downloads → AnnData → All or selected genes → Build",
            "Open the H5AD in Scanpy with expression and metadata aligned.",
            "Interactive exports are bounded and may be sampled.",
        ),
    ]
    for tab, (title, steps, result, caution) in zip(tabs, guides):
        with tab:
            st.subheader(title)
            parts = steps.split(" → ")
            cols = st.columns(len(parts))
            for i, (col, part) in enumerate(zip(cols, parts)):
                with col:
                    st.markdown(
                        f'<div style="background:white;border:1px solid #dce6ed;border-top:4px solid #16828b;border-radius:12px;padding:18px;min-height:115px"><small>STEP {i + 1:02d}</small><h4>{part}</h4></div>',
                        unsafe_allow_html=True,
                    )
            st.markdown("#### What you will get")
            st.success(result)
            st.info(caution)
            if title == "Continue independently":
                st.code(
                    'import scanpy as sc\nadata = sc.read_h5ad("atlas_subset.h5ad")\nsc.pl.embedding(adata, basis="umap", color="refined_cell_type")',
                    language="python",
                )
    st.markdown("### Understand the metadata before interpreting results")
    st.markdown(
        "**Study → Sample → Cell** · Patient IDs link samples where available. **L0 → L5** describes cell identity, not sample origin."
    )
    st.markdown("### Check study suitability")
    st.markdown(
        "**Sampling** · Compare physical sampling site with primary site. For a metastatic cohort, select the sample type and review individual evidence.  \n**Methods** · Compare cells versus nuclei, enrichment, chemistry, preservation and reference genome. Confirm each source measured the genes of interest.  \n**Reproducibility** · Save the cohort settings, sample table, gene identifiers and plot seed. Record your software revision and data checksums."
    )
    st.caption(
        "Use Metadata Explorer for definitions, coverage and the observed hierarchy. Cells within a sample are not independent replicates."
    )
