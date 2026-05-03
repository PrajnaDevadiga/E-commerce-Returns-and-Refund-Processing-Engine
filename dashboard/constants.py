"""Shared styling and thresholds for the Streamlit dashboard."""

from __future__ import annotations

RETURN_WINDOW_DAYS = 7

# Status colors (Approved / Rejected / Late)
STATUS_COLORS: dict[str, str] = {
    "APPROVED": "#22c55e",
    "REJECTED": "#ef4444",
    "LATE": "#f97316",
}

WINDOW_BUCKET_COLORS: dict[str, str] = {
    "Within 7 days": "#22c55e",
    "After 7 days": "#f97316",
    "Invalid / N/A": "#94a3b8",
    "Before order": "#cbd5e1",
}

HIGH_RETURN_ALERT_THRESHOLD = 2
