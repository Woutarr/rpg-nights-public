"""Payment log read models and CSV export."""
from __future__ import annotations

import csv
import io
from datetime import timezone
from typing import Optional

from app.domain.media.entity import AuditLog
from app.domain.night.payment_log_schemas import PaymentLogEntryRead
from app.domain.user.entity import User


def payment_log_entry_from_audit(
    log: AuditLog, actor: Optional[User]
) -> PaymentLogEntryRead:
    new_data = log.new_data or {}
    old_data = log.old_data or {}
    paid = new_data.get("paid")
    if paid is None:
        paid = old_data.get("paid", False)
    actor_name = "—"
    actor_email = ""
    if actor is not None:
        actor_name = actor.full_name or actor.email
        actor_email = actor.email
    return PaymentLogEntryRead(
        id=log.id,
        created_at=log.created_at,
        accepted_by_name=actor_name,
        accepted_by_email=actor_email,
        table_title=str(
            new_data.get("table_title") or old_data.get("table_title") or ""
        ),
        player_name=str(
            new_data.get("player_name") or old_data.get("player_name") or ""
        ),
        paid=bool(paid),
        booking_id=log.entity_id,
    )


def payment_log_csv_bytes(items: list[PaymentLogEntryRead]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "time_utc",
            "accepted_by",
            "email",
            "table",
            "player",
            "paid",
            "booking_id",
        ]
    )
    for row in items:
        writer.writerow(
            [
                row.created_at.astimezone(timezone.utc).strftime(
                    "%Y-%m-%d %H:%M:%S UTC"
                ),
                row.accepted_by_name,
                row.accepted_by_email,
                row.table_title,
                row.player_name,
                "true" if row.paid else "false",
                str(row.booking_id),
            ]
        )
    # Excel-friendly UTF-8 BOM
    return "\ufeff".encode("utf-8") + buf.getvalue().encode("utf-8")