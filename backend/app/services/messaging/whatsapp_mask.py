"""Phone masking for WhatsApp integration display."""
from __future__ import annotations

import re


def mask_phone_number(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 6:
        return "***"
    visible_prefix = digits[:3] if len(digits) > 10 else digits[:2]
    visible_suffix = digits[-3:]
    hidden_len = max(0, len(digits) - len(visible_prefix) - len(visible_suffix))
    stars = "*" * min(hidden_len, 6)
    return f"+{visible_prefix}{stars} {visible_suffix}"