import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio

PALETTE = [
    "#167D91",
    "#E69F00",
    "#7768AE",
    "#009E73",
    "#CC6677",
    "#4477AA",
    "#AA4499",
    "#88CCEE",
    "#999933",
    "#DDCC77",
    "#332288",
    "#44AA99",
]
SCALE = [
    [0, "#edf2f6"],
    [0.25, "#b6d7df"],
    [0.5, "#54a3b4"],
    [0.75, "#176c91"],
    [1, "#243b70"],
]


def setup():
    pio.templates["atlas"] = go.layout.Template(
        layout=dict(
            paper_bgcolor="white",
            plot_bgcolor="white",
            font=dict(family="Arial, sans-serif", size=13, color="#243b53"),
            colorway=PALETTE,
            colorscale=dict(sequential=SCALE),
            hoverlabel=dict(bgcolor="white", font_size=13),
            xaxis=dict(gridcolor="#edf1f5", zeroline=False, automargin=True),
            yaxis=dict(gridcolor="#edf1f5", zeroline=False, automargin=True),
        )
    )
    pio.templates.default = "atlas"
    px.defaults.color_discrete_sequence = PALETTE
    px.defaults.color_continuous_scale = SCALE


def finish(fig):
    fig.update_layout(
        template="atlas",
        margin=dict(l=35, r=30, t=55, b=55),
        legend_title_text="",
        legend=dict(itemsizing="constant", font=dict(size=11)),
        hoverlabel=dict(namelength=-1),
    )
    for tr in fig.data:
        if tr.type == "bar":
            tr.update(marker_line_width=0)
            if tr.orientation == "h":
                fig.update_yaxes(autorange="reversed")
        elif tr.type == "pie":
            tr.update(
                textinfo="percent",
                sort=False,
                marker=dict(line=dict(color="white", width=2)),
            )
        elif tr.type == "violin":
            tr.update(points=False, meanline_visible=True)
        elif tr.type == "heatmap":
            tr.update(xgap=2, ygap=2)
    return fig
