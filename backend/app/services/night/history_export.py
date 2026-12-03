"""CSV export for admin session history."""
from __future__ import annotations

from datetime import timezone

from app.domain.night.schemas import NightHistoryAdminRead
from app.services.csv_export import rows_to_csv_bytes


def night_history_admin_csv_bytes(items: list[NightHistoryAdminRead]) -> bytes:
    header = [
        "starts_at_utc",
        "ends_at_utc",
        "organization",
        "title",
        "status",
        "host",
        "game_system",
        "venue",
        "confirmed",
        "paid",
        "table_id",
    ]
    rows = (
        [
            item.occurrence_starts_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            item.occurrence_ends_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            item.organization_name,
            item.title,
            item.status,
            item.host_name,
            item.game_system_name or "",
            item.venue_path or "",
            item.confirmed_count,
            item.paid_count,
            str(item.id),
        ]
        for item in items
    )
    return rows_to_csv_bytes(header, rows)