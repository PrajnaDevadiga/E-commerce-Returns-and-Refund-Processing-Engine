"""Unit tests for returns and refund processing."""

from datetime import date

from refund_engine import (
    evaluate_refund,
    load_orders,
    process_return_row,
    process_returns,
)


def test_invalid_order_rejected(tmp_path):
    orders_file = tmp_path / "orders.csv"
    returns_file = tmp_path / "returns.csv"
    orders_file.write_text(
        "order_id,customer_id,product_id,quantity,order_amount,order_date\n"
        "O1,C1,P1,1,100,2024-01-01\n",
        encoding="utf-8",
    )
    returns_file.write_text(
        "return_id,order_id,return_date,reason\n"
        "R1,MISSING,2024-01-05,NOT_NEEDED\n",
        encoding="utf-8",
    )
    orders = load_orders(orders_file)
    row = {
        "return_id": "R1",
        "order_id": "MISSING",
        "return_date": "2024-01-05",
        "reason": "NOT_NEEDED",
    }
    out = process_return_row(row, orders)
    assert out["status"] == "REJECTED"
    assert out["refund_amount"] == 0.0


def test_invalid_date_rejected(tmp_path):
    orders_file = tmp_path / "orders.csv"
    orders_file.write_text(
        "order_id,customer_id,product_id,quantity,order_amount,order_date\n"
        "O1,C1,P1,1,100,2024-01-01\n",
        encoding="utf-8",
    )
    orders = load_orders(orders_file)
    row = {
        "return_id": "R1",
        "order_id": "O1",
        "return_date": "not-a-date",
        "reason": "NOT_NEEDED",
    }
    out = process_return_row(row, orders)
    assert out["status"] == "REJECTED"
    assert out["refund_amount"] == 0.0


def test_full_refund_within_window():
    r = evaluate_refund(
        order_amount=250.0,
        order_date=date(2024, 6, 1),
        return_date=date(2024, 6, 7),
        reason="NOT_NEEDED",
    )
    assert r.status == "APPROVED"
    assert r.refund_amount == 250.0
    assert r.days_since_order == 6


def test_late_return_no_refund():
    r = evaluate_refund(
        order_amount=250.0,
        order_date=date(2024, 6, 1),
        return_date=date(2024, 6, 10),
        reason="NOT_NEEDED",
    )
    assert r.status == "LATE"
    assert r.refund_amount == 0.0
    assert r.days_since_order == 9


def test_damaged_full_refund():
    r = evaluate_refund(
        order_amount=999.5,
        order_date=date(2024, 1, 1),
        return_date=date(2024, 3, 1),
        reason="DAMAGED",
    )
    assert r.status == "APPROVED"
    assert r.refund_amount == 999.5


def test_refund_calculation(tmp_path):
    orders_file = tmp_path / "orders.csv"
    returns_file = tmp_path / "returns.csv"
    orders_file.write_text(
        "order_id,customer_id,product_id,quantity,order_amount,order_date\n"
        "O1,C1,P1,1,123.45,2024-01-01\n",
        encoding="utf-8",
    )
    returns_file.write_text(
        "return_id,order_id,return_date,reason\n"
        "R1,O1,2024-01-03,NOT_NEEDED\n",
        encoding="utf-8",
    )
    report_path = tmp_path / "refund_report.csv"
    summary_path = tmp_path / "return_summary.json"
    rows, summary = process_returns(
        orders_file,
        returns_file,
        report_path,
        summary_path,
    )
    assert len(rows) == 1
    assert rows[0]["status"] == "APPROVED"
    assert rows[0]["refund_amount"] == 123.45
    assert summary["total_refund_amount"] == 123.45
    assert report_path.is_file()
    assert summary_path.is_file()
