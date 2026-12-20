import io
import json
import os
import pathlib

import pandas as pd
import plotly.express as px
import streamlit as st

from cohort import execute, known, load_samples
from polish import finish, setup
from portal import LABELS, metadata, style, tutorial

st.set_page_config(page_title="PanCancer Atlas Explorer", layout="wide", page_icon="🧬")
setup()
style()
online = os.getenv("ATLAS_METADATA_ONLY") == "1"
root = pathlib.Path(os.environ.get("ATLAS_CACHE", "data/atlas_cache")).resolve()
m = json.loads((root / "manifest.json").read_text())


evidence_path = pathlib.Path(
    os.getenv("ATLAS_SAMPLE_METADATA", "data/sample_metadata_final.tsv")
)


@st.cache_data(show_spinner=False)
def read_samples(path, stamp):
    return load_samples(path)


evidence = read_samples(
    evidence_path, evidence_path.stat().st_mtime_ns if evidence_path.is_file() else 0
)


# Keep atlas-wide summaries warm when users switch filters or pages.
revision = (online, str(root), (root / "cells.parquet").stat().st_mtime_ns,
            str(evidence_path), evidence_path.stat().st_mtime_ns if evidence_path.is_file() else 0)


@st.cache_data(max_entries=12, show_spinner=False)
def atlas_summary(version, sql):
    return execute(root, evidence, sql)


@st.cache_data(max_entries=6 if online else 14, show_spinner=False)
def filtered_query(version, sql, args):
    return execute(root, evidence, sql, args)


def query(sql, args=()):
    if online and not args and ("GROUP BY" in sql or "count(" in sql):
        return atlas_summary(revision, sql)
    return filtered_query(revision, sql, args)


def quoted(s):
    return '"' + s.replace('"', '""') + '"'


def download(d, key):
    st.download_button(
        "Download CSV",
        d.to_csv(index=False),
        key + ".csv",
        key="dl_" + key,
        on_click="ignore",
    )


def table(d, key):
    st.dataframe(d, hide_index=True)
    download(d, key)


def chart(fig, key):
    finish(fig)
    st.plotly_chart(fig, width="stretch", key=key)
    with st.expander("Export interactive figure"):
        if st.checkbox("Prepare standalone HTML", key="make_" + key):
            st.download_button(
                "Download HTML",
                fig.to_html(include_plotlyjs=True),
                key + ".html",
                key="html_" + key,
                on_click="ignore",
            )


def choose(label, options, default, key):
    return st.selectbox(
        label,
        options,
        index=options.index(default) if default in options else 0,
        key=key,
        format_func=lambda v: LABELS.get(v, v),
    )


cols = query("DESCRIBE cells")
fields = [c for c in cols.column_name if c != "row_id" and not c.startswith("X_umap")]
cats = [
    c
    for c in cols.loc[cols.column_type.isin(["VARCHAR", "BOOLEAN"]), "column_name"]
    if c not in ["_index", "atlas_cell_id"]
]
visual = [c for c in fields if c not in ["_index", "atlas_cell_id"]]
groups = [
    c for c in cats if c not in ["Sample_uid", "Patient_uid", "geo_sample_accession"]
]


@st.cache_data(max_entries=64)
def values(c, version):
    return query(
        f"SELECT DISTINCT {quoted(c)} v FROM cells WHERE {quoted(c)} IS NOT NULL ORDER BY 1 LIMIT 20000"
    ).v.tolist()


def reset():
    for k in list(st.session_state):
        if k.startswith(
            (
                "filter_",
                "range_",
                "study_search",
                "inspect_keys",
                "studies_scope",
                "qc_fields",
            )
        ):
            del st.session_state[k]


page = (
    st.segmented_control(
        "Navigation",
        [
            "Overview",
            "Study Explorer",
            "Atlas Analysis",
            "Metadata Explorer",
            "Downloads",
            "Tutorial",
        ],
        default="Overview",
        key="nav",
        required=True,
        selection_mode="single",
        label_visibility="collapsed",
    )
    or "Overview"
)
if online:
    st.sidebar.info("Metadata edition · Filters and counts use every matching cell. Only the UMAP limits displayed points. Expression requires the full local edition.")
st.sidebar.header("Research cohort")
st.sidebar.caption(
    "Choose a population once. Your selection follows you across analysis and downloads."
)
st.sidebar.button("Reset cohort", on_click=reset)
selected = st.sidebar.multiselect(
    "Studies · empty means all",
    values("study_key", revision),
    key="studies_scope",
    help="Recovered study when available. Atlas labels are used as a fallback.",
)
st.sidebar.caption(
    "Mined fields come from the sample TSV. Combine values within a field with OR and different fields with AND."
)
clauses = []
args = []


def add(c, v):
    if v:
        clauses.append(quoted(c) + " IN (" + ",".join("?" for _ in v) + ")")
        args.extend(v)


add("study_key", selected)
for c in st.sidebar.multiselect(
    "Metadata filters",
    [c for c in cats if c != "study_key"],
    key="filter_fields",
    format_func=lambda c: LABELS.get(c, c),
):
    add(c, st.sidebar.multiselect(LABELS.get(c, c), values(c, revision), key="filter_" + c))
numeric = [v for v in fields if v.startswith("qc_") and v not in cats]
if numeric:
    for c in st.sidebar.multiselect(
        "Numeric QC ranges",
        numeric,
        key="qc_fields",
        format_func=lambda v: LABELS.get(v, v),
    ):
        lo, hi = st.sidebar.columns(2)
        lower = lo.number_input("Min " + c, value=None, key="range_lo_" + c)
        upper = hi.number_input("Max " + c, value=None, key="range_hi_" + c)
        for op, bound in [(">=", lower), ("<=", upper)]:
            if bound is not None:
                clauses.append(quoted(c) + op + "?")
                args.append(bound)
w = " WHERE " + " AND ".join(clauses) if clauses else ""
args = tuple(args)


def Q(sql, extra=""):
    return query(sql + w + extra, args)


def counts(a, b=None, measure="Cells"):
    metric = {
        "Cells": "count(*)",
        "Samples": "count(DISTINCT " + known("Sample_uid") + ")",
        "Patients": "count(DISTINCT " + known("Patient_uid") + ")",
        "Studies": "count(DISTINCT study_key)",
    }[measure]
    return Q(
        "SELECT "
        + ",".join(map(quoted, [a] + ([b] if b else [])))
        + f",{metric} AS n FROM cells",
        " GROUP BY ALL ORDER BY n DESC",
    )


n = int(Q("SELECT count(*) n FROM cells").n.iloc[0])
st.sidebar.metric("Matching cells", f"{n:,}")
st.sidebar.caption(
    f"{100 * n / max(1, m['cells']):.1f}% of atlas cells · empty filters = all"
)
st.sidebar.progress(min(1.0, n / max(1, m["cells"])))
if not n and page not in ["Metadata Explorer", "Tutorial"]:
    st.warning("No matching cells")
    st.stop()
x, y = "X_umap_x", "X_umap_y"


def sample(columns, limit, seed=42):
    if online:
        from lightweight import points
        return points(root, evidence, columns, w, args, n, limit, seed)
    return Q(
        "SELECT "
        + ",".join(map(quoted, dict.fromkeys(["row_id"] + columns)))
        + " FROM cells",
        f" ORDER BY hash(row_id,{int(seed)}),row_id LIMIT {int(limit)}",
    )


def clean(d, columns):
    for c in columns:
        d[c] = d[c].astype("string").fillna("(missing)").astype(str)
    return d


# Limit presentation only. Keep all columns available to filters and analysis.
core_fields = {
    *(f"refined_l{i}" for i in range(6)), "refined_cell_type", "Cancer", "Subtype",
    "Tissue", "Organ", "site_primary_site", "site_sampling_site", "site_sample_type",
    "site_histology", "site_tissue_region", "site_treatment_status", "site_cell_enrichment",
    "study_key", "assay", "cnv_status",
}
extended = st.sidebar.toggle(
    "Show additional metadata", key="extended_metadata",
    help="Expand Overview and Metadata Explorer only. Study Explorer always shows available sample details. Filters and counts stay unchanged.",
)
if page == "Metadata Explorer":
    metadata(query, fields if extended else [c for c in fields if c in core_fields], quoted)
elif page == "Tutorial":
    tutorial(online)
elif page == "Overview":
    d = Q(
        f"SELECT count(*) cells,count(DISTINCT study_key) studies,count(DISTINCT {known('Sample_uid')}) samples,count(DISTINCT {known('Patient_uid')}) patients FROM cells"
    ).iloc[0]
    for c, (k, v) in zip(
        st.columns(5),
        [
            ("Cells", d.cells),
            ("Atlas genes", m["genes"]),
            ("Studies", d.studies),
            ("Samples", d.samples),
            ("Patients", d.patients),
        ],
    ):
        c.metric(k, f"{int(v):,}")
    st.subheader("Explore metadata distributions")
    st.caption(
        "Choose a grouping to compare atlas populations. Counts are calculated from the complete filtered scope."
    )
    a, b, c, e = st.columns(4)

    def form(v):
        return LABELS.get(v, v)

    overview_groups = groups if extended else [c for c in groups if c in core_fields]
    g = a.selectbox("Group by", overview_groups, index=overview_groups.index("Cancer"), format_func=form)
    measure = c.selectbox("Measure", ["Cells", "Samples", "Patients", "Studies"])
    kind = e.selectbox(
        "Chart",
        ["Horizontal bar", "Vertical bar", "Donut", "Treemap"]
        if measure == "Cells"
        else ["Horizontal bar", "Vertical bar"],
    )
    color = (
        b.selectbox(
            "Colour by", ["None"] + [v for v in overview_groups if v != g], format_func=form
        )
        if kind not in ["Donut", "Treemap"]
        else "None"
    )
    if g in [
        "site_sampling_site",
        "Organ",
        "site_sample_type",
        "site_primary_site",
        "mined_organ_mismatch",
    ]:
        st.info(
            "Use sample type for metastasis. The primary site, physical sampling site and original atlas organ can differ."
        )
    if g.startswith("mined_") or color.startswith("mined_"):
        st.caption(
            "Mined annotations repeat across cells from each sample. Check Sample metadata link and review flags. NA means no label and not_stated means the source was silent."
        )
    d = counts(
        g, None if color == "None" or kind in ["Donut", "Treemap"] else color, measure
    )
    d = clean(d, [v for v in d if v != "n"])
    top = st.slider("Maximum groups", 5, 100, 25)
    full_counts = d.copy()
    ranking = (
        clean(counts(g, None, measure), [g])
        if color != "None" and measure != "Cells"
        else d.groupby(g, as_index=False).n.sum()
    )
    keep = ranking.nlargest(top, "n")[g]
    d = d[d[g].isin(keep)]
    if d.empty or d.n.sum() == 0:
        st.info("No known IDs for this measure. Choose Cells.")
        st.stop()
    hue = color if color in d else None
    if online and hue and d[hue].nunique() > 250:
        st.info("Choose a colour field with fewer categories or download the counts.")
        table(full_counts, "overview_counts")
        st.stop()
    fig = (
        px.treemap(d, path=[g], values="n")
        if kind == "Treemap"
        else px.pie(d, names=g, values="n", hole=0.65)
        if kind == "Donut"
        else px.bar(
            d,
            x="n" if kind == "Horizontal bar" else g,
            y=g if kind == "Horizontal bar" else "n",
            color=hue,
            labels=LABELS,
            barmode="stack" if measure == "Cells" else "group",
            orientation="h" if kind == "Horizontal bar" else "v",
        )
    )
    fig.update_layout(
        title=measure + " by " + LABELS.get(g, g),
        height=max(420, min(1200, 28 * len(keep) + 120))
        if kind == "Horizontal bar"
        else 480,
    )
    chart(fig, "overview")
    with st.expander("View underlying counts and download"):
        table(full_counts, "overview_counts")
    st.caption(
        "The chart shows top groups. The CSV includes all groups. Distinct IDs may overlap between categories."
    )
elif page == "Study Explorer":
    from study import show_studies

    show_studies(Q, table, evidence, chart, fields)
elif page == "Atlas Analysis":
    mode = (
        st.segmented_control(
            "Analysis",
            ["UMAP", "Composition", "Cross-tabs"] + ([] if online else ["Gene expression"]),
            default="UMAP", key="analysis_mode",
        )
        or "UMAP"
    )
    if mode in ["UMAP", "Gene expression"]:
        limit = st.slider(
            "Display cells", 1000, 100000 if online else 250000, 30000, 1000, key="shared_limit"
        )
        seed = st.number_input("Sampling seed", 0, 999999, 42, key="shared_seed")
        size = st.slider("Point size", 1, 8, 3, key="shared_size")
        opacity = st.slider("Opacity", 0.1, 1.0, 0.7, key="shared_opacity")
        with st.expander("Cell inspection & plot appearance", expanded=True):
            hover = st.multiselect(
                "Metadata shown when hovering over a cell",
                fields,
                default=[
                    c
                    for c in [
                        "atlas_cell_id",
                        "refined_cell_type",
                        "Cancer",
                        "original_study",
                        "Sample_uid",
                        "site_sampling_site",
                    ]
                    if c in fields
                ],
                max_selections=6 if online else 12,
                key="hover_fields",
                format_func=lambda c: LABELS.get(c, c),
            )
            palette = st.selectbox(
                "Colour palette",
                ["Atlas", "Safe", "Dark24", "Pastel"],
                key="plot_palette",
            )
            px.defaults.color_discrete_sequence = {
                "Atlas": __import__("polish").PALETTE,
                "Safe": px.colors.qualitative.Safe,
                "Dark24": px.colors.qualitative.Dark24,
                "Pastel": px.colors.qualitative.Pastel,
            }[palette]
            st.caption(
                "Hover over any point to inspect its selected annotations. All panels use the same sampled cells."
            )
        panel_height = st.slider(
            "UMAP panel height (px)",
            280,
            650,
            380,
            10,
            key="umap_panel_height",
            help="Adjust vertical space; width follows the browser automatically.",
        )

        def scatter(d, c):
            z = clean(d.copy(), [v for v in dict.fromkeys([c] + hover) if v in cats])
            return px.scatter(
                z,
                x=x,
                y=y,
                color=c,
                render_mode="webgl",
                hover_data={
                    **{v: True for v in hover},
                    "row_id": True,
                    x: False,
                    y: False,
                },
                labels={
                    **LABELS,
                    "row_id": "Atlas row",
                    "expression": "Stored expression",
                },
            )

        def umap(d, c, key):
            if c in cats:
                d = clean(d.copy(), [c])
            fig = scatter(d, c)
            fig.update_traces(marker=dict(size=size, opacity=opacity))
            fig.update_xaxes(constrain="domain")
            fig.update_yaxes(scaleanchor="x", scaleratio=1, constrain="domain")
            fig.update_layout(
                autosize=True, height=panel_height, margin=dict(l=20, r=20, t=35, b=30)
            )
            chart(fig, key)

    if mode == "UMAP":
        cs = st.multiselect(
            "Colour panels",
            visual,
            default=["refined_cell_type", "Cancer"],
            max_selections=2 if online else 6,
            format_func=lambda v: LABELS.get(v, v),
        )
        selected_annotations = [c for c in cs if c.startswith("refined_")]
        if selected_annotations:
            st.caption("AnnData obs columns · " + ", ".join(f"`{c}`" for c in selected_annotations))
        d = sample([x, y] + cs + hover, limit, seed)
        if online:
            method = f"sampled after filtering · seed {seed}" if len(d) < n else "all matching cells"
            st.caption(f"Showing {len(d):,} of {n:,} cells · {method}. Use Composition for exact counts.")
            if any(c in cats and d[c].nunique() > 250 for c in cs):
                st.warning("Too many legend entries. Narrow the cohort or choose a broader colour field.")
                st.stop()
        if cs:
            from plotly.subplots import make_subplots

            # Independent legends and continuous scales, with linked coordinate axes.
            panels = [scatter(clean(d.copy(), [c]) if c in cats else d, c) for c in cs]
            layout_mode = (
                st.segmented_control(
                    "Panel arrangement",
                    ["Side by side", "Stacked"],
                    default="Side by side",
                    key="umap_arrangement",
                )
                or "Side by side"
            )
            nc = min(2, len(cs)) if layout_mode == "Side by side" else 1
            nr = (len(cs) + nc - 1) // nc
            row_height = panel_height
            fig = make_subplots(
                rows=nr,
                cols=nc,
                subplot_titles=[LABELS.get(c, c) for c in cs],
                horizontal_spacing=0.08 if nc == 2 else 0.05,
                vertical_spacing=min(0.09, 0.4 / nr),
            )
            for i, (c, panel) in enumerate(zip(cs, panels)):
                k = i + 1
                suffix = str(k) if k > 1 else ""
                legend = "legend" + suffix
                coloraxis = "coloraxis" + suffix
                axis = fig.layout["xaxis" + suffix]
                ya = fig.layout["yaxis" + suffix]
                left, right = axis.domain
                bottom, top = ya.domain
                axis.domain = [left, left + (right - left) * 0.63]
                lx = axis.domain[1] + 0.012
                fig.update_layout(
                    {
                        legend: dict(
                            x=lx,
                            y=top,
                            xanchor="left",
                            yanchor="top",
                            title=dict(text=LABELS.get(c, c)),
                            font=dict(size=10),
                            itemsizing="constant",
                            groupclick="toggleitem",
                        )
                    }
                )
                for tr in panel.data:
                    tr.update(
                        marker=dict(size=size, opacity=opacity),
                        legendgroup=f"{k}:{tr.name}",
                        legend=legend,
                    )
                    if tr.marker.coloraxis:
                        tr.marker.coloraxis = coloraxis
                        ca = panel.layout.coloraxis.to_plotly_json()
                        ca["colorbar"] = dict(
                            x=lx,
                            y=(top + bottom) / 2,
                            len=(top - bottom) * 0.8,
                            thickness=12,
                            title=dict(text=LABELS.get(c, c), side="right"),
                        )
                        fig.update_layout({coloraxis: ca})
                    else:
                        tr.showlegend = True
                    fig.add_trace(tr, row=i // nc + 1, col=i % nc + 1)
                fig.layout.annotations[i].x = sum(axis.domain) / 2
            fig.update_xaxes(
                matches="x",
                constrain="domain",
                showgrid=False,
                showticklabels=False,
                title_text="UMAP 1",
            )
            fig.update_yaxes(
                matches="y",
                constrain="domain",
                showgrid=False,
                showticklabels=False,
                title_text="UMAP 2",
            )
            # Only the reference y axis is scale-anchored; other axes match its range.
            fig.layout.xaxis.matches = None
            fig.layout.yaxis.matches = None
            fig.layout.yaxis.scaleanchor = "x"
            fig.layout.yaxis.scaleratio = 1
            fig.update_layout(
                autosize=True,
                height=row_height * nr,
                dragmode="pan",
                hovermode="closest",
                uirevision=str((tuple(cs), limit, seed, w, args, layout_mode)),
            )
            chart(fig, "linked_umaps")
            st.caption(
                "Same cells and linked zoom/pan. Each panel has its own legend or colour scale. Click legend entries to toggle that panel only. Use Stacked for narrow windows or long legends. Adjust panel height if needed."
            )
            with st.expander("Inspect individual displayed cells"):
                rid = st.selectbox("Atlas row", d.row_id.tolist(), key="inspect_row")
                st.dataframe(
                    d.loc[d.row_id == rid, ["row_id"] + list(dict.fromkeys(cs + hover))]
                    .T.rename(columns=lambda _: "Value")
                    .astype(str),
                    width="stretch",
                )
        download(d, "umap_points")
    elif mode in ["Composition", "Cross-tabs"]:
        a = choose("Rows / group", groups, "Cancer", "group")
        b = choose(
            "Columns / colour", [c for c in groups if c != a], "refined_l3", "colour"
        )
        d = clean(counts(a, b), [a, b])
        scale = st.radio(
            "Scale",
            ["Counts", "Row percentages", "Column percentages"],
            horizontal=True,
        )
        d["value"] = (
            d.n
            if scale == "Counts"
            else 100
            * d.n
            / d.groupby(a if scale == "Row percentages" else b).n.transform("sum")
        )
        if online and (d[b].nunique() > 250 or d[a].nunique() * d[b].nunique() > 100000):
            st.info("Too many categories to render. Download the exact counts or narrow your filters.")
            table(d, "aggregate")
            st.stop()
        if mode == "Composition":
            chart(px.bar(d, x=a, y="value", color=b, labels=LABELS), "composition")
        else:
            chart(
                px.imshow(
                    d.pivot(index=a, columns=b, values="value").fillna(0),
                    aspect="auto",
                    labels={"x": LABELS.get(b, b), "y": LABELS.get(a, a)},
                    color_continuous_scale="Teal",
                ),
                "cross_tabs",
            )
        table(d, "aggregate")
    else:
        from expression import read_genes

        genes = query('SELECT gene_id,"_index" AS name FROM genes')
        labels = dict(zip(genes.gene_id, genes.name))
        frequencies = genes.name.value_counts(dropna=False).to_dict()
        gs = st.multiselect(
            "Genes",
            list(labels),
            format_func=lambda g: (
                str(labels[g]) if frequencies[labels[g]] == 1 else f"{labels[g]} [{g}]"
            ),
            max_selections=5,
        )
        group = choose("Group by", groups, "refined_cell_type", "expr_group")
        st.warning(
            "Sampled expression; stored scale unverified. Unmeasured genes may appear as zero. CSR fallback can be slow."
        )
        if gs:
            selected_gene_rows = query(
                "SELECT * FROM genes WHERE gene_id IN ("
                + ",".join("?" for g in gs)
                + ")",
                tuple(gs),
            )
            with st.expander(
                "Gene coverage by source · check before comparing studies"
            ):
                st.caption(
                    "Only compare sources where the feature was measured. A present_ flag describes a source collection and cannot confirm measurement in each cell."
                )
                table(selected_gene_rows, "feature_availability")
        expr_request = (w, args, tuple(gs), group, tuple(hover), limit, seed)
        if gs and st.button("Load expression"):
            d = sample([x, y, group] + hover, limit, seed)
            with st.spinner("Reading selected genes together from the atlas"):
                matrix = read_genes(root, m, gs, d.row_id.to_numpy())
            st.session_state["expr_cache"] = (expr_request, d, matrix)
        last = st.session_state.get("expr_cache")
        if gs and last is not None and last[0] == expr_request:
            d, matrix = last[1].copy(), last[2]
            summaries = []
            st.caption(
                f"Expression results for {len(d):,} displayed cells of {n:,} matching cells. Seed {seed}."
            )
            d = clean(d, [group])
            for j, g in enumerate(gs):
                v = matrix[:, j]
                st.markdown(f"#### {labels[g]} · feature {g}")
                z = d.assign(expression=v)
                umap(z, "expression", "gene_" + str(g))
                chart(
                    px.violin(z, x=group, y="expression", box=True, labels=LABELS), "violin_" + str(g)
                )
                s = (
                    z.assign(detected=v > 0)
                    .groupby(group, dropna=False)
                    .agg(
                        cells=("expression", "size"),
                        mean=("expression", "mean"),
                        percent=("detected", "mean"),
                    )
                    .reset_index()
                )
                s["percent"] *= 100
                s["gene"] = f"{labels[g]} [{g}]"
                summaries.append(s)
                d[f"{labels[g]} [{g}]"] = v
            s = pd.concat(summaries)
            chart(
                px.scatter(
                    s,
                    x="gene",
                    y=group,
                    size="percent",
                    color="mean",
                    size_max=28,
                    range_color=None,
                    labels={
                        **LABELS,
                        "percent": "Detected cells (%)",
                        "mean": "Mean stored expression",
                    },
                    title="Marker expression · size = detection, colour = mean",
                ),
                "dotplot",
            )
            download(d, "expression")
            table(s, "expression_summary")
elif online:
    st.header("Continue your analysis")
    st.write("Download exact sample counts for this cohort or export the displayed coordinates in Atlas Analysis → UMAP. For expression and AnnData subsets, use the full release on your compute node.")
    st.download_button("Save cohort settings", json.dumps(dict(where=w, parameters=args, matching_cells=n), default=str), "cohort.json")
    if st.button("Prepare sample summary"):
        table(Q("SELECT study_key, Sample_uid, count(*) cells FROM cells", " GROUP BY ALL"), "sample_summary")
else:
    st.subheader("Take your analysis further")
    st.caption("Export the current global scope for independent Scanpy or R analysis.")
    st.info(
        "The full expression matrix is in pan_cancer_atlas_release.h5ad from SURFfilesender. Use it directly for the entire atlas. The downloads below are subsets."
    )
    st.markdown("### 01 · Analysis-ready AnnData")
    st.caption(
        "Includes stored expression X, curated obs, gene annotations var and original UMAP. UCE is omitted to keep downloads manageable."
    )
    gene_mode = st.radio(
        "Expression content", ["All genes", "Selected genes"], horizontal=True
    )
    gg = query('SELECT gene_id,"_index" AS name FROM genes')
    names = dict(zip(gg.gene_id, gg.name))
    chosen_genes = (
        st.multiselect(
            "Select genes", list(names), format_func=lambda g: f"{names[g]} [{g}]"
        )
        if gene_mode == "Selected genes"
        else None
    )
    cap = st.number_input("Cells in H5AD (maximum 20,000)", 1, 20000, min(5000, n))
    st.info(
        f"Will export {min(cap, n):,} of {n:,} matching cells · "
        + ("reproducible sample, seed 42" if cap < n else "all matching cells")
        + ". Limit of 30 million stored entries. Mined TSV extras are available in Study Explorer."
    )
    st.caption(
        "Keep the sample metadata table for joining on Sample_uid. The H5AD contains the original curated cell fields."
    )
    if st.button(
        "Build AnnData subset",
        type="primary",
        disabled=gene_mode == "Selected genes" and not chosen_genes,
    ):
        from exports import subset_bytes

        try:
            ids = sample([], cap).row_id.to_numpy()
            payload = subset_bytes(
                os.environ.get("ATLAS_SOURCE") or m["source"], ids, chosen_genes
            )
            st.session_state["h5ad_payload"] = (
                payload,
                w,
                args,
                cap,
                gene_mode,
                chosen_genes,
            )
        except Exception as e:
            st.error(str(e))
    saved = st.session_state.get("h5ad_payload")
    if saved and saved[1:] == (w, args, cap, gene_mode, chosen_genes):
        st.download_button(
            "Download analysis-ready H5AD",
            saved[0],
            "atlas_subset.h5ad",
            mime="application/octet-stream",
        )
        st.code(
            'import scanpy as sc\nadata = sc.read_h5ad("atlas_subset.h5ad")\nprint(adata)\n# adata.X: stored expression; adata.obs: cell metadata',
            language="python",
        )
    st.caption(
        "When scope exceeds the cap, cells are reproducibly sampled (seed 42). Stored expression is not renormalised."
    )
    st.markdown("### 02 · Metadata and coordinates")
    cs = st.multiselect(
        "Metadata columns",
        fields,
        format_func=lambda c: f"{c} · {LABELS[c]}" if c.startswith("refined_") and c in LABELS else c,
        default=["Study", "Sample_uid", "Cancer", "refined_cell_type"],
    )
    limit = st.number_input("Maximum rows", 1000, 250000, 100000, 1000)
    if st.button("Prepare metadata and UMAP export"):
        d = sample(cs + [x, y], limit)
        download(d, "filtered_metadata")
        buf = io.BytesIO()
        d.to_parquet(buf, index=False)
        st.download_button(
            "Download Parquet", buf.getvalue(), "filtered_metadata.parquet"
        )
        st.caption(
            f"{len(d):,} of {n:,} matching cells · "
            + ("sampled with seed 42" if len(d) < n else "all matching cells")
        )
    if st.button("Prepare sample summary"):
        table(
            Q(
                "SELECT Sample_uid,original_study,count(*) cells FROM cells",
                " GROUP BY ALL",
            ),
            "sample_summary",
        )
    st.download_button(
        "Download filter settings",
        json.dumps(
            {
                "where": w,
                "parameters": args,
                "matching_cells": n,
                "h5ad_cell_cap": cap,
                "h5ad_seed": 42,
                "gene_ids": chosen_genes,
                "app": "2.6",
                "atlas_cells": m["cells"],
            },
            default=str,
            indent=2,
        ),
        "filters.json",
    )
