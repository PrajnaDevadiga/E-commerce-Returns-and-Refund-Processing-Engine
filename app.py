"""
Streamlit dashboard — E-commerce Returns & Refund Processing.

Reads refund_report.csv and return_summary.json from the project folder (or optional uploads).
Orders.csv is merged when present for customer/product analytics and alerts.

Run: streamlit run app.py
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.charts import (
    refund_per_customer_fig,
    refund_per_order_fig,
    refund_trend_line_fig,
    status_bar_fig,
    summary_pie_fig,
    window_count_fig,
    window_impact_fig,
)
from dashboard.constants import HIGH_RETURN_ALERT_THRESHOLD, STATUS_COLORS
from dashboard.data_loader import (
    enrich_with_orders,
    filter_report,
    load_orders_optional,
    load_refund_report,
    load_summary,
    order_details_row,
)

BASE_DIR = Path(__file__).resolve().parent

DISPLAY_COLUMNS_BASE = [
    "return_id",
    "order_id",
    "customer_id",
    "product_id",
    "order_date",
    "return_date",
    "reason",
    "status",
    "refund_amount",
    "window_bucket",
]


@st.cache_data(show_spinner=False)
def cached_report(path_str: str) -> pd.DataFrame:
    return load_refund_report(path_str)


@st.cache_data(show_spinner=False)
def cached_summary(path_str: str) -> dict:
    return load_summary(path_str)


def _table_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in DISPLAY_COLUMNS_BASE if c in df.columns]


def _inject_style() -> None:
    st.markdown(
        """
        <style>
            .block-container { padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1200px; }
            div[data-testid="stMetricValue"] { font-size: 1.65rem; font-weight: 700; }
            .dash-card {
                border-radius: 14px;
                padding: 14px 16px;
                border: 1px solid #e5e7eb;
                background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
                margin-bottom: 8px;
            }
            .dash-insight span.label { color:#64748b; font-size: 0.85rem; }
            .dash-insight span.val { font-weight:700; font-size: 1.25rem; color:#0f172a; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _metrics_row(filtered: pd.DataFrame) -> None:
    total = len(filtered)
    approved = int((filtered["status"] == "APPROVED").sum()) if total else 0
    rejected = int((filtered["status"] == "REJECTED").sum()) if total else 0
    late = int((filtered["status"] == "LATE").sum()) if total else 0
    refund_total = float(filtered["refund_amount"].sum()) if total else 0.0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("📦 Total Returns", f"{total:,}")
    c2.metric("✅ Approved", f"{approved:,}", help="Refund issued (approved)")
    c3.metric("🚫 Rejected", f"{rejected:,}")
    c4.metric("⏰ Late", f"{late:,}")
    c5.metric("💰 Refunds Paid", f"{refund_total:,.2f}")


def _order_lookup_ui(df_full: pd.DataFrame) -> None:
    st.subheader("🔍 Order / return lookup")
    col_a, col_b = st.columns([1, 2])
    ids = sorted({str(x) for x in df_full["order_id"].dropna().unique()})
    with col_a:
        pick = st.selectbox("Select Order ID", options=["—"] + ids, index=0)
    with col_b:
        manual = st.text_input("Or type Order ID", placeholder="e.g. O003")

    oid = manual.strip() if manual.strip() else (None if pick == "—" else pick)
    if not oid:
        st.info("Choose an Order ID or type one to see return details.")
        return

    rows = order_details_row(df_full, oid)
    if rows.empty:
        st.warning(f"No return record found for **{oid}**.")
        return

    for _, row in rows.iterrows():
        st.markdown("#### Return record")
        d1, d2 = st.columns(2)
        with d1:
            st.write("**Return ID:**", row.get("return_id", "—"))
            st.write("**Order ID:**", row.get("order_id", "—"))
            if "customer_id" in row and pd.notna(row.get("customer_id")):
                st.write("**Customer ID:**", row.get("customer_id"))
            if "product_id" in row and pd.notna(row.get("product_id")):
                st.write("**Product ID:**", row.get("product_id"))
            st.write("**Order date:**", row.get("order_date", "—"))
        with d2:
            st.write("**Return date:**", row.get("return_date", "—"))
            st.write("**Reason:**", row.get("reason", "—"))
            status = str(row.get("status", ""))
            color = STATUS_COLORS.get(status, "#334155")
            st.markdown(
                f"**Status:** <span style='color:{color};font-weight:700'>{status}</span>",
                unsafe_allow_html=True,
            )
            st.write("**Refund amount:**", f"{float(row.get('refund_amount', 0)):,.2f}")
        st.caption(f"Return window bucket: **{row.get('window_bucket', '—')}**")
        st.divider()


def _alerts_section(df: pd.DataFrame) -> None:
    st.subheader("🚨 Alerts & hot spots")
    notes: list[str] = []

    if "product_id" in df.columns:
        vc = df["product_id"].dropna().astype(str).value_counts()
        hot_p = vc[vc >= HIGH_RETURN_ALERT_THRESHOLD]
        if not hot_p.empty:
            notes.append(
                "**Products with elevated return counts** (≥ "
                f"{HIGH_RETURN_ALERT_THRESHOLD}): "
                + ", ".join(hot_p.index.tolist())
            )

    if "customer_id" in df.columns:
        cc = df["customer_id"].dropna().astype(str).value_counts()
        hot_c = cc[cc >= HIGH_RETURN_ALERT_THRESHOLD]
        if not hot_c.empty:
            notes.append(
                "**Customers with frequent returns**: "
                + ", ".join(f"{c} ({int(cc[c])})" for c in hot_c.index)
            )

    rej_rate = float((df["status"] == "REJECTED").mean()) if len(df) else 0.0
    if rej_rate >= 0.25 and len(df) >= 4:
        notes.append(f"**High rejection rate** in current view: **{rej_rate * 100:.1f}%**.")

    late_rate = float((df["status"] == "LATE").mean()) if len(df) else 0.0
    if late_rate >= 0.25 and len(df) >= 4:
        notes.append(f"**Late returns are prominent**: **{late_rate * 100:.1f}%** of filtered rows.")

    if not notes:
        st.success("No alerts for the current dataset / filters.")
        return
    for n in notes:
        st.markdown(f"- {n}")


def _top_products(df: pd.DataFrame) -> None:
    if "product_id" not in df.columns or df["product_id"].isna().all():
        return
    st.subheader("📦 Top returned products")
    sub = (
        df.dropna(subset=["product_id"])
        .groupby("product_id", as_index=False)
        .agg(returns=("return_id", "count"), refund=("refund_amount", "sum"))
        .sort_values("returns", ascending=False)
        .head(10)
    )
    st.dataframe(sub, use_container_width=True, hide_index=True)


def main() -> None:
    st.set_page_config(
        page_title="Returns & Refunds Dashboard",
        page_icon="📦",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_style()
    st.title("📊 Returns & refund intelligence")
    st.caption(
        "Monitor outcomes, refunds, rejection drivers, and return-window behavior — powered by "
        "`refund_report.csv` + `return_summary.json`."
    )

    report_default = BASE_DIR / "refund_report.csv"
    summary_default = BASE_DIR / "return_summary.json"
    orders_default = BASE_DIR / "orders.csv"

    st.sidebar.markdown("### ⚙️ Data sources")
    up_csv = st.sidebar.file_uploader("Replace refund CSV (optional)", type=["csv"])
    up_json = st.sidebar.file_uploader("Replace summary JSON (optional)", type=["json"])
    if st.sidebar.button("🔄 Clear caches"):
        st.cache_data.clear()
        st.rerun()

    # --- Load ---
    try:
        if up_csv is not None:
            df_raw = load_refund_report(io.BytesIO(up_csv.getvalue()))
        elif report_default.is_file():
            df_raw = cached_report(str(report_default))
        else:
            st.error(f"Missing `{report_default.name}`. Place it next to `app.py` or upload a CSV.")
            st.stop()

        if up_json is not None:
            summary = json.loads(up_json.getvalue().decode("utf-8"))
        elif summary_default.is_file():
            summary = cached_summary(str(summary_default))
        else:
            summary = {}
            st.sidebar.warning("`return_summary.json` not found — JSON insights limited.")

        orders_df = load_orders_optional(orders_default) if orders_default.is_file() else None
        df_full = enrich_with_orders(df_raw, orders_df)

    except Exception as exc:  # pragma: no cover - UI safety
        st.exception(exc)
        st.stop()

    # --- Sidebar filters ---
    st.sidebar.markdown("### 🎛️ Filters")
    all_status = sorted(df_full["status"].dropna().unique().tolist()) if len(df_full) else []
    sel_status = st.sidebar.multiselect("Status", options=all_status, default=all_status)

    all_reasons = sorted({str(x) for x in df_full["reason"].dropna().unique()}) if len(df_full) else []
    sel_reasons = st.sidebar.multiselect("Return reason", options=all_reasons, default=all_reasons)

    use_dates = st.sidebar.checkbox("Filter by return date range", value=False)
    date_range = None
    if use_dates and len(df_full):
        mn = df_full["return_date_parsed"].min()
        mx = df_full["return_date_parsed"].max()
        if pd.notna(mn) and pd.notna(mx):
            dr = st.sidebar.date_input(
                "Return date range",
                value=(mn.date(), mx.date()),
                help="Rows with unparsable return dates are excluded while this filter is on.",
            )
            if isinstance(dr, tuple) and len(dr) == 2:
                date_range = dr
        else:
            st.sidebar.caption("No valid return dates available for filtering.")

    free_text = st.sidebar.text_input("Search (ID / reason / status)", value="")

    sort_by = st.sidebar.selectbox(
        "Sort table by",
        options=["return_date", "order_id", "refund_amount", "status"],
        index=0,
    )
    sort_desc = st.sidebar.checkbox("Descending", value=True)

    filtered = filter_report(
        df_full,
        statuses=sel_status if sel_status else None,
        reasons=sel_reasons if sel_reasons else None,
        date_range=date_range if use_dates else None,
        search_text=free_text,
    )

    # --- KPI ---
    st.markdown("### 🔝 Key metrics")
    _metrics_row(filtered)

    # --- Lookup + summary ---
    row_a, row_b = st.columns((1.05, 1.0))
    with row_a:
        _order_lookup_ui(df_full)
    with row_b:
        st.subheader("📈 Summary insights (JSON + filtered)")
        if summary:
            c1, c2, c3 = st.columns(3)
            tr = int(summary.get("total_returns", 0))
            ta = float(summary.get("total_refund_amount", 0.0))
            rej = int(summary.get("rejected", 0))
            rej_pct = (rej / tr * 100.0) if tr else 0.0
            c1.markdown(
                f"<div class='dash-card dash-insight'><span class='label'>File total returns</span><br>"
                f"<span class='val'>{tr:,}</span></div>",
                unsafe_allow_html=True,
            )
            c2.markdown(
                f"<div class='dash-card dash-insight'><span class='label'>File refunds issued</span><br>"
                f"<span class='val'>{ta:,.2f}</span></div>",
                unsafe_allow_html=True,
            )
            c3.markdown(
                f"<div class='dash-card dash-insight'><span class='label'>Rejection rate (file)</span><br>"
                f"<span class='val'>{rej_pct:.1f}%</span></div>",
                unsafe_allow_html=True,
            )

        fv_total = len(filtered)
        fv_rej = int((filtered["status"] == "REJECTED").sum()) if fv_total else 0
        fv_pct = (fv_rej / fv_total * 100.0) if fv_total else 0.0
        st.caption(f"Filtered view — rejection rate: **{fv_pct:.1f}%** ({fv_rej}/{fv_total}).")

        pie_vals = summary if summary else {}
        pt = int(pie_vals.get("total_returns", fv_total))
        pa = int(pie_vals.get("approved", 0))
        pr = int(pie_vals.get("rejected", 0))
        pl = int(pie_vals.get("late", 0))
        if pt == 0 and fv_total:
            pa = int((filtered["status"] == "APPROVED").sum())
            pr = int((filtered["status"] == "REJECTED").sum())
            pl = int((filtered["status"] == "LATE").sum())
            pt = fv_total
        st.plotly_chart(summary_pie_fig(pt, pa, pr, pl), use_container_width=True)

    # --- Insights charts ---
    st.markdown("### 📊 Return status insights")
    if filtered.empty:
        st.warning("No rows match your filters — relax filters in the sidebar.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(status_bar_fig(filtered), use_container_width=True)
            st.caption("Rejection-heavy views often point to bad data quality or strict policy gates.")
        with c2:
            st.plotly_chart(window_count_fig(filtered), use_container_width=True)
            st.caption("Late returns (orange status) vs window buckets highlights post-window behavior.")

        st.markdown("### ⏱️ Return window vs refunds")
        w1, w2 = st.columns(2)
        with w1:
            st.plotly_chart(window_impact_fig(filtered), use_container_width=True)
        with w2:
            st.markdown("**Within 7 days** usually aligns with payable refunds; **after 7 days** can be $0 unless DAMAGED.")

        st.markdown("### 💰 Refund analysis")
        g1, g2 = st.columns(2)
        with g1:
            st.plotly_chart(refund_per_order_fig(filtered), use_container_width=True)
        cust = refund_per_customer_fig(filtered)
        with g2:
            if cust is not None:
                st.plotly_chart(cust, use_container_width=True)
            else:
                st.info("Add `orders.csv` (with `customer_id`) next to `app.py` to enable customer refund bars.")

        st.plotly_chart(refund_trend_line_fig(filtered), use_container_width=True)

    # --- Alerts & products ---
    _alerts_section(filtered)
    _top_products(filtered)

    # --- Table + download ---
    st.markdown("### 📋 Refund report table")
    cols = _table_columns(filtered)
    sort_col_map = {
        "return_date": "return_date_parsed",
        "order_id": "order_id",
        "refund_amount": "refund_amount",
        "status": "status",
    }
    sort_key = sort_col_map.get(sort_by, sort_by)
    base = filtered.copy()
    if sort_key in base.columns:
        base = base.sort_values(sort_key, ascending=not sort_desc, na_position="last")
    view = base[cols].copy() if cols else base.copy()

    st.dataframe(
        view,
        use_container_width=True,
        hide_index=True,
        column_config={
            "refund_amount": st.column_config.NumberColumn("Refund", format="%.2f"),
        },
    )

    csv_bytes = view.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="📥 Download filtered report (CSV)",
        data=csv_bytes,
        file_name="refund_report_filtered.csv",
        mime="text/csv",
    )

    st.caption(
        "**Layout:** sidebar = global filters & data; top = KPIs; middle = lookup + JSON summary; "
        "charts = status → window impact → refunds; bottom = alerts, product table, full data + export."
    )


if __name__ == "__main__":
    main()
