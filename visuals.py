"""Responsive chart helpers. No map service required."""

import json
from functools import lru_cache
import textwrap
import numpy as np
import plotly.express as px
import plotly.graph_objects as go


@lru_cache
def shapes():
    """Read simplified DataMeet polygons from disk, retaining interior rings."""
    return json.load(open("states.geojson", encoding="utf8"))["features"]


def polygons():
    """Iterate polygon rings, flattening multipolygons."""
    for f in shapes():
        geometry = f["geometry"]
        groups = geometry["coordinates"]
        for group in groups if geometry["type"] == "MultiPolygon" else [groups]:
            yield f["id"], group


def map_figure(frame):
    """Render state shapes locally as SVG, including small islands."""
    values = frame.set_index("state").cr.to_dict()
    high = max(values.values()) or 1
    fig = go.Figure()
    for state in sorted(f["id"] for f in shapes()):
        x, y = [], []
        for name, rings in polygons():
            if name == state:
                for ring in rings:
                    for lon, lat in ring:
                        x.append(lon)
                        y.append(lat)
                    x.append(None)
                    y.append(None)
        fill = (
            px.colors.sample_colorscale("Teal", [0.15 + 0.85 * values[state] / high])[0]
            if state in values
            else "#e2e7ea"
        )
        value = f"₹{values[state]:,.2f} cr" if state in values else "No records"
        fig.add_scatter(
            x=x,
            y=y,
            mode="lines",
            line=dict(color="white", width=0.6),
            fill="toself",
            fillcolor=fill,
            hoveron="fills",
            name=state,
            text=f"{state} · {value}",
            hoverinfo="text",
        )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1.06)
    fig.update_layout(
        height=480,
        margin=dict(l=5, r=5, t=8, b=8),
        showlegend=False,
        dragmode="zoom",
        plot_bgcolor="white",
    )
    return fig


def chart(i, frame, show_map=False):
    """Select a readable encoding, preserving true dates and numeric order."""
    x, y = frame.columns[:2]
    horizontal = i in [3, 4, 7, 8, 9, 11, 12, 15, 16, 17, 21, 23, 24, 25, 27, 28]
    if show_map:
        return map_figure(frame)
    if i == 22:
        # Use zero for unobserved payment methods in years with records.
        matrix = frame.pivot(index="yr", columns="payment", values="pct").fillna(0)
        if len(matrix) > 1:
            fig = px.area(matrix, x=matrix.index, y=matrix.columns)
        else:
            fig = px.bar(
                matrix, x=matrix.index.astype(str), y=matrix.columns, barmode="stack"
            )
        fig.update_yaxes(range=[0, 100])
        fig.update_layout(
            legend=dict(orientation="h", y=-0.26, title_text="", font_size=11)
        )
    elif i == 14:
        matrix = frame.pivot(
            index="cohort_year", columns="years_later", values="retained_pct"
        )
        fig = px.imshow(
            matrix,
            zmin=0,
            zmax=100,
            color_continuous_scale="Teal",
            aspect="auto",
            labels=dict(color="%"),
        )
        fig.update_xaxes(dtick=1)
        fig.update_yaxes(dtick=1)
        fig.update_layout(coloraxis_showscale=False)
    elif horizontal:
        ordered = frame.iloc[::-1]
        labels = ["<br>".join(textwrap.wrap(str(v), 16)) for v in ordered[x]]
        fig = px.bar(
            ordered, x=y, y=labels, orientation="h", color_discrete_sequence=["#00796E"]
        )
        fig.update_yaxes(type="category", tickfont_size=11)
    elif i in [1, 2, 6, 18, 26, 29, 30] and len(frame) > 1:
        fig = px.line(
            frame,
            x=x,
            y=y,
            markers=len(frame) < 25,
            color_discrete_sequence=["#00796E"],
        )
    else:
        fig = px.bar(frame, x=x, y=y, color_discrete_sequence=["#00796E"])
    fig.update_layout(
        height=max(
            380, (52 if i in [12, 28] else 32) * len(frame) + 100 if horizontal else 380
        ),
        margin=dict(
            l=130 if horizontal else 70, r=24, t=20, b=75 if not horizontal else 58
        ),
        xaxis_title=None,
        yaxis_title=None,
        showlegend=i == 22,
        plot_bgcolor="#f7f9f9",
        font_color="#163748",
    )
    fig.update_xaxes(automargin=True, tickangle=0 if horizontal else -30)
    fig.update_yaxes(automargin=True)
    if x in ["yr", "launch_year", "mo"] and i != 22:
        fig.update_xaxes(type="category")
    if i == 22:
        fig.update_xaxes(type="category")
    if x in ["period", "future_month"] or "qtr" in x:
        indices = np.linspace(0, len(frame) - 1, min(len(frame), 5), dtype=int)
        fig.update_xaxes(
            type="category",
            tickmode="array",
            tickvals=indices.tolist(),
            ticktext=frame.iloc[indices, 0].astype(str).tolist(),
        )
    return fig
