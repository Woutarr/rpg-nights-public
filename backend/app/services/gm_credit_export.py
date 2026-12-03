"""CSV export for GM credit admin data."""
from __future__ import annotations

from datetime import timezone

from app.domain.gm_credit.schemas import GmCreditAdminTransactionRead
from app.services.csv_export import rows_to_csv_bytes


def gm_credit_transactions_csv_bytes(items: list[GmCreditAdminTransactionRead]) -> bytes:
    header = ["created_at_utc", "kind", "amount", "user_name", "user_email", "detail", "status"]
    rows = (
        [
            item.created_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            item.kind,
            item.amount,
            item.user_name,
            item.user_email,
            item.detail or "",
            item.status or "",
        ]
        for item in items
    )
    return rows_to_csv_bytes(header, rows)