"""
E-commerce returns and refund processing engine.
Loads orders and returns, validates records, computes refunds, writes reports.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

DATE_FMT = "%Y-%m-%d"
RETURN_WINDOW_DAYS = 7


def parse_date(value: str | None) -> date | None:
    if value is None or not str(value).strip():
        return None
    try:
        return datetime.strptime(str(value).strip(), DATE_FMT).date()
    except ValueError:
        return None


def load_orders(path: str | Path) -> dict[str, dict[str, Any]]:
    """Load orders keyed by order_id. order_date stored as date object."""
    path = Path(path)
    orders: dict[str, dict[str, Any]] = {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            oid = (row.get("order_id") or "").strip()
            if not oid:
                continue
            od = parse_date(row.get("order_date"))
            if od is None:
                continue
            try:
                amount = float(row.get("order_amount") or 0)
            except ValueError:
                amount = 0.0
            orders[oid] = {
                "order_id": oid,
                "customer_id": (row.get("customer_id") or "").strip(),
                "product_id": (row.get("product_id") or "").strip(),
                "quantity": row.get("quantity"),
                "order_amount": amount,
                "order_date": od,
            }
    return orders


def load_returns(path: str | Path) -> list[dict[str, str]]:
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@dataclass(frozen=True)
class RefundResult:
    status: str
    refund_amount: float
    order_date: date | None
    days_since_order: int | None


def evaluate_refund(
    order_amount: float,
    order_date: date,
    return_date: date,
    reason: str,
) -> RefundResult:
    """
    Business rules:
    - Invalid timeline (return before order): REJECTED
    - DAMAGED: FULL REFUND, APPROVED (always)
    - Within RETURN_WINDOW_DAYS from order_date: FULL REFUND, APPROVED
    - After window (non-damaged): NO REFUND, LATE
    """
    reason_u = (reason or "").strip().upper()
    delta = (return_date - order_date).days
    if delta < 0:
        return RefundResult("REJECTED", 0.0, order_date, delta)

    if reason_u == "DAMAGED":
        return RefundResult("APPROVED", order_amount, order_date, delta)

    if delta > RETURN_WINDOW_DAYS:
        return RefundResult("LATE", 0.0, order_date, delta)

    return RefundResult("APPROVED", order_amount, order_date, delta)


def process_return_row(
    ret: dict[str, str],
    orders: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Single return row -> report dict including validation."""
    return_id = (ret.get("return_id") or "").strip()
    order_id = (ret.get("order_id") or "").strip()
    reason = (ret.get("reason") or "").strip()
    return_date = parse_date(ret.get("return_date"))

    base: dict[str, Any] = {
        "return_id": return_id,
        "order_id": order_id,
        "return_date": ret.get("return_date", "").strip(),
        "reason": reason,
        "order_date": "",
        "status": "",
        "refund_amount": 0.0,
    }

    if return_date is None:
        base["status"] = "REJECTED"
        base["refund_amount"] = 0.0
        return base

    order = orders.get(order_id)
    if order is None:
        base["status"] = "REJECTED"
        base["refund_amount"] = 0.0
        return base

    order_date: date = order["order_date"]
    base["order_date"] = order_date.isoformat()
    order_amount = float(order["order_amount"])

    result = evaluate_refund(order_amount, order_date, return_date, reason)
    base["status"] = result.status
    base["refund_amount"] = round(result.refund_amount, 2)
    return base


def process_returns(
    orders_path: str | Path,
    returns_path: str | Path,
    report_path: str | Path = "refund_report.csv",
    summary_path: str | Path = "return_summary.json",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    orders = load_orders(orders_path)
    returns_rows = load_returns(returns_path)
    report_rows: list[dict[str, Any]] = []
    for ret in returns_rows:
        report_rows.append(process_return_row(ret, orders))

    summary = build_summary(report_rows)
    write_refund_report(report_path, report_rows)
    write_summary(summary_path, summary)
    return report_rows, summary


def build_summary(report_rows: list[dict[str, Any]]) -> dict[str, Any]:
    approved = sum(1 for r in report_rows if r["status"] == "APPROVED")
    rejected = sum(1 for r in report_rows if r["status"] == "REJECTED")
    late = sum(1 for r in report_rows if r["status"] == "LATE")
    total_refund = round(sum(float(r["refund_amount"]) for r in report_rows), 2)
    return {
        "total_returns": len(report_rows),
        "approved": approved,
        "rejected": rejected,
        "late": late,
        "total_refund_amount": total_refund,
    }


def write_refund_report(path: str | Path, rows: list[dict[str, Any]]) -> None:
    path = Path(path)
    fieldnames = [
        "return_id",
        "order_id",
        "order_date",
        "return_date",
        "reason",
        "status",
        "refund_amount",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def write_summary(path: str | Path, summary: dict[str, Any]) -> None:
    path = Path(path)
    with path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)


def main() -> None:
    root = Path(__file__).resolve().parent
    process_returns(
        root / "orders.csv",
        root / "returns.csv",
        root / "refund_report.csv",
        root / "return_summary.json",
    )


if __name__ == "__main__":
    main()
