"""Plotly chart builders (interactive hover, consistent colors)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from dashboard.constants import STATUS_COLORS, WINDOW_BUCKET_COLORS


def status_bar_fig(df: pd.DataFrame) -> go.Figure:
    counts = df["status"].value_counts()
    order = ["APPROVED", "REJECTED", "LATE"]
    x = [s for s in order if s in counts.index]
    y = [int(counts[s]) for s in x]
    colors = [STATUS_COLORS.get(s, "#64748b") for s in x]
    fig = go.Figure(
        data=[
            go.Bar(
                x=x,
                y=y,
                marker_color=colors,
                text=y,
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>Count: %{y}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title="Return status distribution",
        xaxis_title="Status",
        yaxis_title="Count",
        bargap=0.35,
        height=380,
        margin=dict(t=60, b=48, l=48, r=24),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.95)",
    )
    fig.update_yaxes(gridcolor="#e2e8f0")
    return fig


def refund_per_order_fig(df: pd.DataFrame, top_n: int = 12) -> go.Figure:
    sub = df.groupby("order_id", as_index=False)["refund_amount"].sum().sort_values(
        "refund_amount", ascending=False
    ).head(top_n)
    fig = px.bar(
        sub,
        x="order_id",
        y="refund_amount",
        color="refund_amount",
        color_continuous_scale=["#ecfdf5", "#059669"],
        text=sub["refund_amount"].map(lambda v: f"{v:,.0f}"),
    )
    fig.update_traces(hovertemplate="<b>%{x}</b><br>Refund: %{y:,.2f}<extra></extra>")
    fig.update_layout(
        title=f"Top {top_n} orders by refund amount",
        xaxis_title="Order ID",
        yaxis_title="Refund amount",
        height=400,
        coloraxis_showscale=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.95)",
        margin=dict(t=60, b=48, l=48, r=24),
    )
    fig.update_yaxes(gridcolor="#e2e8f0")
    return fig


def refund_trend_line_fig(df: pd.DataFrame) -> go.Figure:
    sub = df.dropna(subset=["return_date_parsed"]).copy()
    sub["ret_day"] = sub["return_date_parsed"].dt.normalize()
    daily = sub.groupby("ret_day", as_index=False)["refund_amount"].sum().sort_values("ret_day")
    if daily.empty:
        fig = go.Figure()
        fig.update_layout(
            title="Refund trend over return date (no valid dates)",
            height=320,
            annotations=[dict(text="No parsable return dates in current filter", x=0.5, y=0.5, showarrow=False)],
        )
        return fig
    fig = px.line(daily, x="ret_day", y="refund_amount", markers=True)
    fig.update_traces(
        line_color="#2563eb",
        marker=dict(size=9, color="#1d4ed8"),
        hovertemplate="Date: %{x|%Y-%m-%d}<br>Refunds: %{y:,.2f}<extra></extra>",
    )
    fig.update_layout(
        title="Daily refund totals (by return date)",
        xaxis_title="Return date",
        yaxis_title="Total refund amount",
        height=400,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.95)",
        margin=dict(t=60, b=48, l=48, r=24),
    )
    fig.update_yaxes(gridcolor="#e2e8f0")
    return fig


def window_impact_fig(df: pd.DataFrame) -> go.Figure:
    bucket_order = ["Within 7 days", "After 7 days", "Invalid / N/A", "Before order"]
    if df.empty:
        g = pd.DataFrame({"window_bucket": bucket_order, "refund": [0.0] * len(bucket_order), "rows": [0] * len(bucket_order)})
    else:
        agg = df.groupby("window_bucket").agg(refund=("refund_amount", "sum"), rows=("order_id", "count"))
        g = agg.reindex(bucket_order).fillna(0).reset_index()
    colors = [WINDOW_BUCKET_COLORS.get(str(b), "#94a3b8") for b in g["window_bucket"]]
    fig = go.Figure(
        data=[
            go.Bar(
                x=g["window_bucket"],
                y=g["refund"],
                marker_color=colors,
                text=[f"{v:,.0f}" for v in g["refund"]],
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>Refund total: %{y:,.2f}<br>Returns: %{customdata}<extra></extra>",
                customdata=g["rows"],
            )
        ]
    )
    fig.update_layout(
        title="Return window vs refund impact",
        xaxis_title="Window bucket",
        yaxis_title="Total refund amount",
        height=400,
        bargap=0.3,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.95)",
        margin=dict(t=60, b=48, l=48, r=24),
    )
    fig.update_yaxes(gridcolor="#e2e8f0")
    return fig


def window_count_fig(df: pd.DataFrame) -> go.Figure:
    """Grouped bars: counts per window bucket split by refund outcome."""
    bucket_order = ["Within 7 days", "After 7 days", "Invalid / N/A", "Before order"]
    status_order = ["APPROVED", "REJECTED", "LATE"]
    if df.empty:
        ct = pd.DataFrame(0, index=bucket_order, columns=status_order)
    else:
        ct = pd.crosstab(df["window_bucket"], df["status"])
        for b in bucket_order:
            if b not in ct.index:
                ct.loc[b] = 0
        ct = ct.reindex(bucket_order).fillna(0)
        for s in status_order:
            if s not in ct.columns:
                ct[s] = 0
        ct = ct[status_order]

    fig = go.Figure()
    for col in ct.columns:
        fig.add_trace(
            go.Bar(
                name=str(col),
                x=[str(i) for i in ct.index],
                y=[int(v) for v in ct[col].tolist()],
                marker_color=STATUS_COLORS.get(str(col), "#64748b"),
                hovertemplate="<b>%{x}</b><br>"
                + str(col)
                + ": %{y}<extra></extra>",
            )
        )
    fig.update_layout(
        barmode="group",
        title="Returns by window bucket and status",
        xaxis_title="Window bucket",
        yaxis_title="Count",
        height=400,
        legend_title="Status",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.95)",
        margin=dict(t=60, b=48, l=48, r=24),
    )
    fig.update_yaxes(gridcolor="#e2e8f0")
    return fig


def refund_per_customer_fig(df: pd.DataFrame, top_n: int = 12) -> go.Figure | None:
    """Refund totals by customer_id when enrichment data exists."""
    if df.empty or "customer_id" not in df.columns:
        return None
    sub = df.dropna(subset=["customer_id"])
    if sub.empty:
        return None
    grp = sub.groupby("customer_id", as_index=False)["refund_amount"].sum().sort_values("refund_amount", ascending=False).head(top_n)
    fig = px.bar(
        grp,
        x="customer_id",
        y="refund_amount",
        color="refund_amount",
        color_continuous_scale=["#fff7ed", "#ea580c"],
        text=grp["refund_amount"].map(lambda v: f"{v:,.0f}"),
    )
    fig.update_traces(hovertemplate="<b>%{x}</b><br>Refund: %{y:,.2f}<extra></extra>")
    fig.update_layout(
        title=f"Top {top_n} customers by refund amount",
        xaxis_title="Customer ID",
        yaxis_title="Refund amount",
        height=400,
        coloraxis_showscale=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.95)",
        margin=dict(t=60, b=48, l=48, r=24),
    )
    fig.update_yaxes(gridcolor="#e2e8f0")
    return fig


def summary_pie_fig(total: int, approved: int, rejected: int, late: int) -> go.Figure:
    labels = ["Approved", "Rejected", "Late"]
    values = [approved, rejected, late]
    if sum(values) == 0:
        fig = go.Figure()
        fig.update_layout(
            title="Outcome mix (no data)",
            height=340,
            annotations=[dict(text="No outcomes to chart", x=0.5, y=0.5, showarrow=False)],
            paper_bgcolor="rgba(0,0,0,0)",
        )
        return fig
    colors = [STATUS_COLORS["APPROVED"], STATUS_COLORS["REJECTED"], STATUS_COLORS["LATE"]]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.45,
                marker=dict(colors=colors, line=dict(color="#fff", width=2)),
                hovertemplate="<b>%{label}</b><br>%{value}<br>%{percent}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=f"Outcome mix (n={total})",
        height=340,
        margin=dict(t=60, b=24, l=24, r=24),
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=True,
        legend_orientation="h",
        legend_yanchor="bottom",
        legend_y=-0.2,
    )
    return fig
