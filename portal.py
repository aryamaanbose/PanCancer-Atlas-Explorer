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
        "cells_or_nuclei": ("Reported input material", "Sample", "Source annotation for the single-cell RNA-seq sample."),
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


def _open_studies():
    st.session_state["nav"] = "Study Explorer"
    st.session_state["study_view"] = "Compare"


def study_guide():
    st.markdown("#### What can you find in Study Explorer?")
    st.markdown(
        "Search for a study accession, sample ID, author, tissue, drug or protocol. "
        "A hit returns the **whole matching study** within your sidebar filters. "
        "Use **Inspect studies** to focus on one or more results."
    )
    st.caption(
        "Fields vary by source. Open each question below to see where to look and how to interpret the results."
    )
    with st.expander("Compare · Which studies have enough samples for my question?", expanded=True):
        st.markdown(
            "Check **Cells**, **Sample IDs**, **Patient IDs** and **Linked IDs**. "
            "A large cell count can come from a single donor. Compare sample and patient counts "
            "by cancer, collection site or treatment before choosing a cohort. "
            "An ID can contribute to several categories.\n\n"
            "Select **Cells** and a refined annotation level to compare cell composition. "
            "The chart shows up to 20 studies ranked by cell count. Open the comparison table "
            "for all selected studies. A linked ID means a matching sample record exists. "
            "Check the coverage of the specific field you need."
        )
    with st.expander("Clinical · Where was the sample taken and what was the clinical context?"):
        st.markdown(
            "- **Origin and collection** — compare the original atlas organ, primary tumour site, "
            "physical sampling site, detailed location, tissue region and procedure. "
            "For example, a lung tumour sampled in the liver can have different primary and sampling sites.\n"
            "- **Sample type** — distinguish primary, metastatic, recurrent, adjacent normal, "
            "healthy donor and blood samples where annotated. Use the sample type to identify metastases. "
            "Organ naming differences alone can produce a mismatch.\n"
            "- **Disease and treatment** — check cancer subtype, histology, clinical label, reported "
            "stage or grade, treatment status and treatment details. Verify whether treatment preceded "
            "collection in the clinical quote. Grade and stage describe different properties.\n"
            "- **Cell enrichment** — check whether the sample represents whole tissue, a sorted "
            "population such as CD45-positive cells, or tumour-enriched material."
        )
    with st.expander("Methods · How was the tissue prepared, sequenced and processed?"):
        st.markdown(
            "- **Preparation** — look for tissue preservation, dissociation and "
            "multiplexing. For the collection procedure and cell sorting, also check **Clinical**.\n"
            "- **Library and sequencing** — compare assay, chemistry version, library strategy, "
            "source, selection and molecule type. Check the sequencer named in the protocol against "
            "the GEO instrument and platform.\n"
            "- **Processing** — inspect the reference genome, processing pipeline and reported QC "
            "thresholds. Look for protocol wording in the technical quote under **Sample record**."
        )
        st.info(
            "Before comparing immune fractions, check whether one study sorted for immune cells. "
            "Sorting changes which populations could enter the experiment."
        )
    with st.expander("Publications · Which paper and dataset describe this sample?"):
        st.markdown(
            "Find the citation, DOI (`paper_doi`) and PubMed ID. Use **Open source** for recognised "
            "links. Compare the atlas study label (`Study`) with the recovered study "
            "(`original_study`) and source dataset.\n\n"
            "Use the sample table to connect `Sample_uid` to a GEO sample accession (GSM), "
            "BioSample or SRA identifier. **Sample record** also links recognised GEO study (GSE), "
            "GSM and E-MTAB identifiers. Check the paper and repository record when a protocol "
            "varies between samples."
        )
    with st.expander("Evidence · What supports the annotation and does it need review?"):
        st.markdown(
            "Check **how the sample was matched** separately from **how strongly the source "
            "supports a label**. Inspect the matching method and confidence, label source, "
            "evidence level, review flags and reasons. Check for discrepancies in tissue, "
            "organ or sequencer annotations.\n\n"
            "Compare the source wording with the assigned label. Look for quote verification "
            "flags and any paper-derived alternatives. A cohort-wide statement may not apply "
            "to every sample. Follow up on low-confidence or conflicting records before inclusion."
        )
    with st.expander("Sample record · Where can I read the original quotes for one sample?"):
        st.markdown(
            "Choose a `Sample_uid` under **Find a sample by ID**. The record shows available "
            "source excerpts above the nonblank fields.\n\n"
            "| Excerpt | What to check |\n"
            "|---|---|\n"
            "| Site quote (`site_quote`) | Organ, biopsy location, lesion type and tissue region |\n"
            "| Clinical quote (`clinical_quote`) | Diagnosis, stage, recurrence and treatment history |\n"
            "| Technical quote (`technical_quote`) | Preservation, dissociation, sorting, library preparation and sequencing |\n"
            "| Paper quote (`p_quote`) | Supporting text from the publication, where available |"
        )
        st.caption("An absent quote does not rule out a treatment, condition or preparation step.")
    with st.expander("All fields · How can I audit or export my sample selection?"):
        st.markdown(
            "Download the CSV for one row per study and known sample ID. Fields prefixed "
            "`atlas__` summarise cell annotations. Compare them with the linked sample metadata "
            "and retain `Sample_uid` for joining to AnnData. Cells without an ID still contribute "
            "to cell counts but cannot appear as identified samples.\n\n"
            "**Coverage** in the detail views uses all distinct known sample IDs in the selection, "
            "including unlinked IDs. **No label** (`NA`) means a label is missing. "
            "**Source silent** (`not_stated`) means the source was read and did not specify a value. "
            "**No TSV match** means the sample ID has no linked metadata row."
        )
    st.markdown("#### Try it · Find liver metastases suitable for comparing immune cells")
    st.markdown(
        "1. Under **Research cohort → Metadata filters**, add **Physical sampling site** = `Liver` and **Sample type** = "
        "`metastasis`. Keep **Primary site** separate so you can compare tumour origins.\n"
        "2. In **Clinical**, use **Inspect sample distribution** to choose cell enrichment. "
        "Limit the table to `whole_tissue` if available. In **Methods**, check the assay "
        "and chemistry. Use the sidebar for criteria you want to keep across views.\n"
        "3. Review individual site, clinical and technical quotes in **Sample record**. "
        "Confirm the original study in **Publications**.\n"
        "4. Return to **Clinical**, reapply the table selection and choose **Use these sample IDs "
        "in Atlas Analysis**. Check the matching cell count, then compare refined cell types. "
        "For all samples in matching studies, choose **Use these studies in Atlas Analysis** instead."
    )
    st.button("Open Study Explorer", on_click=_open_studies, key="guide_studies", type="primary")


def _guide_open(page, mode):
    st.session_state["nav"] = page
    if mode:
        st.session_state["analysis_mode"] = mode


def _guide_button(page, mode=None):
    st.button(f"Open {mode or page}", on_click=_guide_open, args=(page, mode),
              key="guide_" + (mode or page), type="primary")


def tutorial(online=False):
    st.header("Explore the single-cell RNA-seq atlas")
    st.markdown(
        "Use **Research cohort** in the sidebar to choose studies and samples. "
        "Your selection follows you across plots and tables. The buttons below open each view with your current filters."
    )
    names = ["Start here", "Study Explorer", "Composition", "Cross-tabs", "UMAP", "Metadata"]
    if not online:
        names.append("Gene expression")
    tabs = st.tabs(names + ["Downloads"])
    with tabs[0]:
        st.subheader("Which cancers and samples are represented?")
        st.markdown("""
1. Open **Overview**. Leave **Studies** empty for the whole atlas, or select one or more studies in the sidebar.
2. Set **Group by** to **Cancer**, **Colour by** to **Sample type** and **Measure** to **Cells**. Choose **Horizontal bar** to compare the number of cells recovered from each sample type.
3. Switch **Measure** to **Samples** and then **Patients**. A study with many cells may have only a few donors. The same patient can contribute to several groups.
4. Under **Metadata filters**, add **Cancer** and **Physical sampling site**, then choose values for each. Check **Matching cells** after each change.

Multiple values within a field are alternatives. Different fields must all match. Use **Reset cohort** to start over.
""")
        _guide_button("Overview")
    with tabs[1]:
        study_guide()
    with tabs[2]:
        st.subheader("How does cell-type composition vary across studies?")
        st.markdown("""
1. In **Research cohort → Studies**, choose two studies. Under **Metadata filters**, choose a cancer and sampling site shared by both.
2. Open **Atlas Analysis → Composition**. Set **Rows / group** to **Study (recovered or atlas)** and **Columns / colour** to **Refined L1 · Compartment**.
3. Choose **Row percentages**. Each bar totals 100% of the matching cells in that study. Switch to **Counts** to see how many cells support each fraction.
4. Change **Columns / colour** to **Refined L3 · Major cell type** for more detail. To compare primary and metastatic samples, group by **Sample type** instead.

These are proportions of recovered single cells. A CD45-sorted sample can have a higher immune fraction than whole tissue because of sorting. Check **Study Explorer → Clinical → Inspect sample distribution** for cell enrichment before interpreting differences.
""")
        _guide_button("Atlas Analysis", "Composition")
    with tabs[3]:
        st.subheader("Where were metastatic samples collected?")
        st.markdown("""
1. Choose **Reset cohort** if you want all studies. Add **Sample type** in **Metadata filters** and select `metastasis`.
2. Open **Atlas Analysis → Cross-tabs**. Set **Rows / group** to **Primary site** and **Columns / colour** to **Physical sampling site**.
3. With **Counts**, each square shows matching cells for one tumour origin and collection site. Use **Row percentages** to compare collection sites within an origin. Use **Column percentages** to compare origins within a collection site.

For example, a lung primary sampled in the liver contributes to the Lung row and Liver column. Use **Sample type** to identify metastases. A difference between site names alone is insufficient.
""")
        _guide_button("Atlas Analysis", "Cross-tabs")
    with tabs[4]:
        st.subheader("Do the same cell populations appear across studies?")
        st.markdown("""
1. Open **Atlas Analysis → UMAP**. In **Colour panels**, select **Refined L3 · Major cell type** and **Study (recovered or atlas)**.
2. Expand **Cell inspection & plot appearance**. Under **Metadata shown when hovering over a cell**, add **Physical sampling site** and **Sample type**.
3. Zoom into a cluster and compare the same region in both panels. Hover over a cell to read its annotations.
""")
        maximum = "100,000" if online else "250,000"
        st.info(
            f"Display cells starts at 30,000 and goes up to {maximum}. Both panels use the same cells, sampled after filtering. "
            "Keep the same filters, display limit and sampling seed to repeat the view. "
            "For rare groups, filter by cell type until Matching cells fits within the display limit. "
            "Composition and Cross-tabs count every matching cell."
        )
        _guide_button("Atlas Analysis", "UMAP")
    with tabs[5]:
        st.subheader("Which annotation level should I use?")
        st.markdown("""
Open **Metadata Explorer** and use **Find a metadata field** to search for a label or AnnData column such as `refined_l3`. Select **Show example values** to inspect common labels.

| Research question | Field |
|---|---|
| Which broad compartments are present? | Refined L1 · Compartment |
| Which lineages make up a compartment? | Refined L2 · Lineage |
| Which major cell types differ between groups? | Refined L3 · Major cell type |
| Which subtypes are represented? | Refined L4 and L5 |
| Which final label was assigned to each cell? | Refined cell type · Final label |

Select **Load hierarchy with cell counts** to explore L0–L5. Use **Calculate atlas-wide field coverage** to check how often fields are informative. This page covers the full atlas even when your sidebar filters are active.
""")
        _guide_button("Metadata Explorer")
    if not online:
        with tabs[6]:
            st.subheader("Where is a marker expressed?")
            st.markdown("""
1. Open **Atlas Analysis → Gene expression**. In **Genes**, search for a marker such as `CD3D`.
2. Set **Group by** to **Refined L3 · Major cell type** and select **Load expression**.
3. Compare the UMAP with the violin and dot plots. Check **Gene coverage by source** before interpreting zeros. Some studies may not have measured the gene.

The plots and expression CSV use the displayed cells. Check the stored expression scale before comparing studies.
""")
            _guide_button("Atlas Analysis", "Gene expression")
    with tabs[-1]:
        st.subheader("How do I save this comparison?")
        st.markdown(
            "Use **Download CSV** below a composition plot or cross-tab to save the full grouped counts. "
            "In **UMAP**, the CSV contains the displayed points. "
            "For study details, use **Study Explorer → All fields** and retain `Sample_uid` to join records."
        )
        if online:
            st.markdown(
                "In **Downloads**, choose **Save cohort settings** and **Prepare sample summary**. "
                "Record your UMAP seed and display limit separately. "
                "For gene expression or AnnData exports, run the full edition with the SURFfilesender package."
            )
        else:
            st.markdown(
                "In **Downloads → Analysis-ready AnnData**, choose **All genes** or **Selected genes**, set the cell limit and check the export count. "
                "Select **Build AnnData subset**. Cohorts above your limit are sampled with seed 42. "
                "The export supports up to 20,000 cells and 30 million stored entries. "
                "For the complete matrix, use `pan_cancer_atlas_release.h5ad` from SURFfilesender."
            )
        _guide_button("Downloads")
