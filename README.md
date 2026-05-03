# E-commerce Returns & Refund Processing Engine

Python service that loads order and return CSVs, validates each return, joins to orders, applies refund rules, and writes a per-return CSV report plus a JSON summary. Visual display of results can be done using dashboard.

## Requirements

- Python 3.10+
- `pytest` for tests (`pip install -r requirements.txt`)

## Input files

| File | Description |
|------|-------------|
| `orders.csv` | Columns: `order_id`, `customer_id`, `product_id`, `quantity`, `order_amount`, `order_date` (`YYYY-MM-DD`) |
| `returns.csv` | Columns: `return_id`, `order_id`, `return_date`, `reason` |

## Business rules

1. **Return window**: 7 days from `order_date` (inclusive: a return on day 7 after the order date still qualifies for a full refund unless another rule applies).
2. **Within the window** (and return not before order): **full refund** of `order_amount`, status **APPROVED**.
3. **After the window** (non-damaged): **no refund**, status **LATE**.
4. **DAMAGED** (case-insensitive): **full refund** always, status **APPROVED**, even if outside the window.
5. **Invalid `order_id`** (no matching order): status **REJECTED**, refund `0`.
6. **Invalid `return_date`** (not parseable as `YYYY-MM-DD`): status **REJECTED**, refund `0`.
7. **Return date before order date**: status **REJECTED**, refund `0`.

## Usage

From the project directory:

```bash
python refund_engine.py
```

This reads `orders.csv` and `returns.csv` next to `refund_engine.py` and writes:

- `refund_report.csv`
- `return_summary.json`

You can also import and call `process_returns(orders_path, returns_path, report_path, summary_path)` from your own code.

## Streamlit dashboard

Interactive analytics UI reads **`refund_report.csv`** and **`return_summary.json`** from the project folder (with optional CSV/JSON upload in the sidebar). If **`orders.csv`** is present, the app merges **customer** and **product** IDs for customer refund charts, top products, and alerts.

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Layout (brief)

| Area | Purpose |
|------|---------|
| **Sidebar** | Optional file uploads, cache refresh, filters (status, reason, return date range, search), table sort |
| **Top KPI row** | Totals driven by the **filtered** dataset (returns, approved / rejected / late, refunds paid) |
| **Lookup + insights** | Pick or type **Order ID** for row-level detail; JSON summary cards + donut chart |
| **Charts** | Plotly bars/lines: status mix, window × status counts, refund $ by window bucket, refunds by order/customer, daily refund trend |
| **Alerts / products** | Hot products & frequent returners (threshold-based), rejection/late rate callouts |
| **Table + export** | Full filtered grid and **CSV download** |

Colors: green **Approved**, red **Rejected**, orange **Late** (charts and status emphasis).

## Outputs

### `refund_report.csv`

Columns: `return_id`, `order_id`, `order_date`, `return_date`, `reason`, `status`, `refund_amount`.

`status` is one of: **APPROVED**, **REJECTED**, **LATE**.

### `return_summary.json`

Example shape:

```json
{
  "total_returns": 6,
  "approved": 3,
  "rejected": 2,
  "late": 1,
  "total_refund_amount": 9000.0
}
```

(Example matches the sample `orders.csv` / `returns.csv` in this repo after one run.)

## Tests

Run from the project folder (the directory that contains `refund_engine.py`). The repo includes `pytest.ini` with `pythonpath = .` so `import refund_engine` resolves reliably.

By default, pytest runs **coverage** on `refund_engine.py` (via `pytest-cov`): you get a **terminal table** (statements, misses, percentage) and an **HTML report** under `htmlcov/index.html`. The suite **fails if line coverage drops below 80%** (`--cov-fail-under=80`).

```bash
pip install -r requirements.txt
pytest tests/test_refund_engine.py -v
```

Alternatively: `python -m pytest tests/test_refund_engine.py -v`

To run tests **without** coverage (faster): `pytest tests/test_refund_engine.py -v --no-cov`

Required scenarios are covered: invalid order, invalid date, full refund in window, late no refund, damaged full refund, and end-to-end refund amount in the report and summary.

## Project layout

```
.
├── orders.csv
├── returns.csv
├── refund_engine.py
├── app.py                 # Streamlit dashboard entrypoint
├── dashboard/             # Dashboard helpers (data load, Plotly charts)
├── requirements.txt
├── pytest.ini
├── README.md
├── tests/
│   └── test_refund_engine.py
├── refund_report.csv    (generated)
└── return_summary.json  (generated)
```
