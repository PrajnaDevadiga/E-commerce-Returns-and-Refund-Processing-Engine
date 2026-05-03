"""
Load refund_report.csv, return_summary.json, and optionally merge orders.csv
for customer/product analytics.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from dashboard.constants import RETURN_WINDOW_DAYS


def load_refund_report(path: Path | str) -> pd.DataFrame:
    """Read refund CSV and normalize dtypes."""
    df = pd.read_csv(path)
    if df.empty:
        return df
    df["refund_amount"] = pd.to_numeric(df["refund_amount"], errors="coerce").fillna(0.0)
    df["order_date_parsed"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["return_date_parsed"] = pd.to_datetime(df["return_date"], errors="coerce")
    df["days_to_return"] = (df["return_date_parsed"] - df["order_date_parsed"]).dt.days
    df["window_bucket"] = df.apply(_window_bucket, axis=1)
    return df


def _window_bucket(row: pd.Series) -> str:
    od = row.get("order_date_parsed")
    rd = row.get("return_date_parsed")
    if pd.isna(od) or pd.isna(rd):
        return "Invalid / N/A"
    delta = row.get("days_to_return")
    if delta is None or pd.isna(delta):
        return "Invalid / N/A"
    if delta < 0:
        return "Before order"
    if delta <= RETURN_WINDOW_DAYS:
        return "Within 7 days"
    return "After 7 days"


def load_summary(path: Path | str) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f)


def load_orders_optional(path: Path | str) -> pd.DataFrame | None:
    p = Path(path)
    if not p.is_file():
        return None
    return pd.read_csv(p)


def enrich_with_orders(report: pd.DataFrame, orders: pd.DataFrame | None) -> pd.DataFrame:
    """Left-join customer_id and product_id when orders are available."""
    if orders is None or orders.empty:
        return report.assign(
            customer_id=pd.NA,
            product_id=pd.NA,
        )
    cols = [c for c in ["order_id", "customer_id", "product_id", "order_amount"] if c in orders.columns]
    o = orders[cols].drop_duplicates(subset=["order_id"])
    merged = report.merge(o, on="order_id", how="left")
    return merged


def filter_report(
    df: pd.DataFrame,
    statuses: list[str] | None,
    reasons: list[str] | None,
    date_range: tuple[Any, Any] | None,
    search_text: str,
) -> pd.DataFrame:
    """Apply sidebar filters (status, reason, return date range, free-text search)."""
    out = df.copy()
    if statuses:
        out = out[out["status"].isin(statuses)]
    if reasons:
        out = out[out["reason"].astype(str).isin(reasons)]

    if date_range and len(date_range) == 2 and date_range[0] is not None and date_range[1] is not None:
        start_ts = pd.Timestamp(date_range[0]).normalize()
        end_ts = pd.Timestamp(date_range[1]).normalize() + pd.Timedelta(days=1)
        ts = out["return_date_parsed"]
        # Valid return dates only (invalid-date rows excluded while date filter active)
        mask = ts.notna() & (ts >= start_ts) & (ts < end_ts)
        out = out[mask]

    if search_text and search_text.strip():
        q = search_text.strip().upper()
        cols = [c for c in ["order_id", "return_id", "reason", "status"] if c in out.columns]
        if cols:
            mask = pd.Series(False, index=out.index)
            for c in cols:
                mask = mask | out[c].astype(str).str.upper().str.contains(q, na=False)
            out = out[mask]
    return out


def order_details_row(df: pd.DataFrame, order_id: str) -> pd.DataFrame:
    oid = order_id.strip()
    if not oid:
        return df.iloc[0:0]
    return df[df["order_id"].astype(str).str.upper() == oid.upper()]
