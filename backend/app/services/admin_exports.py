"""CSV export for platform admin lists."""
from __future__ import annotations

from datetime import timezone

from app.domain.media.audit_schemas import AuditLogRead
from app.domain.media.email_log_schemas import EmailLogRead
from app.domain.user.schemas import AdminUserRead
from app.services.csv_export import rows_to_csv_bytes


def admin_users_csv_bytes(items: list[AdminUserRead]) -> bytes:
    header = ["name", "email", "global_role", "active", "organizations"]
    rows = (
        [
            (u.full_name or "").strip(),
            u.email,
            u.global_role,
            u.is_active,
            "; ".join(
                f"{o.organization_name} ({o.role})" for o in (u.organizations or [])
            ),
        ]
        for u in items
    )
    return rows_to_csv_bytes(header, rows)


def audit_logs_csv_bytes(items: list[AuditLogRead]) -> bytes:
    header = [
        "created_at_utc",
        "action",
        "entity_type",
        "entity_id",
        "user_id",
        "organization_id",
    ]
    rows = (
        [
            item.created_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            item.action,
            item.entity_type,
            str(item.entity_id),
            str(item.user_id) if item.user_id else "",
            str(item.organization_id) if item.organization_id else "",
        ]
        for item in items
    )
    return rows_to_csv_bytes(header, rows)


def email_logs_csv_bytes(items: list[EmailLogRead]) -> bytes:
    header = [
        "created_at_utc",
        "to_email",
        "to_name",
        "subject",
        "status",
        "backend",
        "error_message",
    ]
    rows = (
        [
            item.created_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            item.to_email,
            item.to_name or "",
            item.subject,
            item.status,
            item.backend,
            item.error_message or "",
        ]
        for item in items
    )
    return rows_to_csv_bytes(header, rows)