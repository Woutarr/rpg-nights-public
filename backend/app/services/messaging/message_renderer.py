"""Render organisation message digests for outbound channels."""
from __future__ import annotations

from typing import List, Literal

from app.domain.messaging.enums import MessageType
from app.services.messaging.digest_renderer import (
    DEFAULT_CHAR_LIMIT,
    MAX_PARTS,
    _format_table_block,
    _pack_parts,
    _venue_header,
    escape_discord_markdown,
    escape_telegram_html,
)
from app.services.messaging.digest_text import (
    LANG_SEPARATOR,
    STRINGS_BY_TYPE,
    day_before_seats_full,
    open_seat_header,
)
from app.services.messaging.digest_types import OrgMessageDigest

RenderStyle = Literal["whatsapp", "discord", "telegram"]


def _format_date(lang: str, iso_date) -> str:
    if lang == "nl":
        return iso_date.strftime("%d-%m-%Y")
    return iso_date.strftime("%Y-%m-%d")


def _cancellation_lines(digest: OrgMessageDigest, lang: str) -> List[str]:
    strings = STRINGS_BY_TYPE[MessageType.CANCELLATIONS][lang]
    lines = [strings["header"]]
    for item in digest.cancellations:
        if item.kind == "occurrence":
            lines.append(strings["occurrence"].format(date=_format_date(lang, item.local_date)))
        else:
            title = item.title or ""
            lines.append(
                strings["table"].format(title=title, date=_format_date(lang, item.local_date))
            )
    return lines


def _seat_label(row, lang: str, message_type: MessageType) -> str:
    strings = STRINGS_BY_TYPE[message_type][lang]
    if message_type == MessageType.DAY_BEFORE_REMINDER and row.is_full:
        return day_before_seats_full(lang, row.max_players)
    available = row.max_players - row.confirmed_count
    return strings["seats"].format(available=available, total=row.max_players)


def _format_table_line(
    digest: OrgMessageDigest,
    row,
    lang: str,
    style: RenderStyle,
    message_type: MessageType,
) -> str:
    from app.services.messaging.digest_renderer import _table_url

    strings = STRINGS_BY_TYPE[message_type][lang]
    seats = _seat_label(row, lang, message_type)
    url = _table_url(digest.org_slug, str(row.table_id), lang)
    title = row.title
    if style == "whatsapp":
        return f"*{title}*\n{seats}\n{url}"
    if style == "telegram":
        safe_title = escape_telegram_html(title)
        return f'<a href="{url}">{safe_title}</a>\n{seats}'
    safe_title = escape_discord_markdown(title)
    return f"[{safe_title}]({url})\n{seats}"


def _render_language_section(
    digest: OrgMessageDigest,
    lang: str,
    style: RenderStyle,
) -> str:
    message_type = digest.message_type
    strings = STRINGS_BY_TYPE[message_type][lang]
    lines: List[str] = []

    if message_type == MessageType.CANCELLATIONS:
        return "\n".join(_cancellation_lines(digest, lang))

    if message_type == MessageType.DAY_BEFORE_REMINDER and digest.target_date:
        lines.append(
            strings["header"].format(date=_format_date(lang, digest.target_date))
        )
    elif message_type == MessageType.OPEN_SEAT_DIGEST:
        # Open-seat header is pluralised by table count (no static "header" string).
        lines.append(open_seat_header(lang, digest.table_count))
    else:
        lines.append(strings["header"])

    if digest.date_groups:
        for dg in digest.date_groups:
            lines.append(strings["date_header"].format(date=_format_date(lang, dg.night_date)))
            multivenue = len(dg.venue_groups) > 1
            for group in dg.venue_groups:
                if multivenue:
                    lines.append(_venue_header(group.venue_name, style))
                for row in group.tables:
                    lines.append(_format_table_line(digest, row, lang, style, message_type))
        return "\n".join(lines)

    multivenue = len(digest.venue_groups) > 1
    for group in digest.venue_groups:
        if multivenue:
            lines.append(_venue_header(group.venue_name, style))
        for row in group.tables:
            lines.append(_format_table_line(digest, row, lang, style, message_type))
    return "\n".join(lines)


def render_org_message(
    digest: OrgMessageDigest,
    *,
    languages: List[str],
    style: RenderStyle = "whatsapp",
    char_limit: int = DEFAULT_CHAR_LIMIT,
    max_parts: int = MAX_PARTS,
    test_prefix: bool = False,
) -> List[str]:
    if digest.is_empty or not languages:
        return []

    message_type = digest.message_type
    sections = [
        _render_language_section(digest, lang, style) for lang in languages
    ]
    combined = LANG_SEPARATOR.join(sections) if len(sections) > 1 else sections[0]
    if test_prefix:
        combined = (
            f"{STRINGS_BY_TYPE[message_type][languages[0]]['test_prefix']}{combined}"
        )

    if len(combined) <= char_limit:
        return [combined]

    from app.services.messaging.digest_renderer import _build_atomic_blocks

    if message_type == MessageType.CANCELLATIONS:
        return [combined[:char_limit]]

    if message_type != MessageType.OPEN_SEAT_DIGEST:
        parts: List[str] = []
        for section in sections:
            if len(section) <= char_limit:
                parts.append(section)
            else:
                parts.append(section[:char_limit])
        return parts[:max_parts]

    from app.services.messaging.digest_renderer import render_open_seat_digest

    return render_open_seat_digest(
        digest,
        languages=languages,
        style=style,
        char_limit=char_limit,
        max_parts=max_parts,
        test_prefix=test_prefix,
    )