"""Render open-seat digests for outbound channels."""
from __future__ import annotations

from typing import List, Literal, Tuple
from urllib.parse import quote

from app.core.config import settings
from app.services.messaging.digest_text import (
    DIGEST_STRINGS,
    LANG_SEPARATOR,
    open_seat_header,
    open_seat_overflow,
    _open_seat_table_count,
)
from app.services.messaging.digest_types import DigestTableRow, OpenSeatDigest

RenderStyle = Literal["whatsapp", "discord", "telegram"]
DEFAULT_CHAR_LIMIT = 4096
DISCORD_CHAR_LIMIT = 2000
MAX_PARTS = 10


def escape_telegram_html(text: str) -> str:
    """Escape characters for Telegram HTML parse mode."""
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    return text.replace(">", "&gt;")


def escape_discord_markdown(text: str) -> str:
    """Escape characters that break Discord markdown link labels."""
    text = text.replace("\\", "\\\\")
    text = text.replace("[", "\\[")
    return text.replace("]", "\\]")
BlockKind = Literal["header", "venue", "table", "lang_break"]


def _table_url(org_slug: str, table_id: str, lang: str) -> str:
    base = settings.FRONTEND_URL.rstrip("/")
    return f"{base}/{lang}/{quote(org_slug)}/nights/tables/{table_id}"


def _org_nights_url(org_slug: str, lang: str) -> str:
    base = settings.FRONTEND_URL.rstrip("/")
    return f"{base}/{lang}/{quote(org_slug)}/nights"


def _format_table_block(
    row: DigestTableRow,
    lang: str,
    style: RenderStyle,
    org_slug: str,
) -> str:
    strings = DIGEST_STRINGS[lang]
    available = row.max_players - row.confirmed_count
    seats = strings["seats"].format(available=available, total=row.max_players)
    url = _table_url(org_slug, str(row.table_id), lang)
    title = row.title
    if style == "whatsapp":
        return f"*{title}*\n{seats}\n{url}"
    if style == "telegram":
        safe_title = escape_telegram_html(title)
        return f'<a href="{url}">{safe_title}</a>\n{seats}'
    safe_title = escape_discord_markdown(title)
    return f"[{safe_title}]({url})\n{seats}"


def _venue_header(venue_name: str, style: RenderStyle) -> str:
    if style == "whatsapp":
        return f"*{venue_name}*"
    if style == "telegram":
        return f"<b>{escape_telegram_html(venue_name)}</b>"
    return f"**{escape_discord_markdown(venue_name)}**"


def _language_section(
    digest: OpenSeatDigest,
    lang: str,
    style: RenderStyle,
    multivenue: bool,
) -> str:
    table_count = _open_seat_table_count(digest)
    lines = [open_seat_header(lang, table_count)]
    for group in digest.venue_groups:
        if multivenue:
            lines.append(_venue_header(group.venue_name, style))
        for row in group.tables:
            lines.append(_format_table_block(row, lang, style, digest.org_slug))
    return "\n".join(lines)


def _build_atomic_blocks(
    digest: OpenSeatDigest,
    languages: List[str],
    style: RenderStyle,
) -> List[Tuple[BlockKind, str]]:
    multivenue = len(digest.venue_groups) > 1
    table_count = _open_seat_table_count(digest)
    blocks: List[Tuple[BlockKind, str]] = []
    for lang_index, lang in enumerate(languages):
        if lang_index > 0:
            blocks.append(("lang_break", LANG_SEPARATOR))
        blocks.append(("header", open_seat_header(lang, table_count)))
        for group in digest.venue_groups:
            if multivenue:
                blocks.append(("venue", _venue_header(group.venue_name, style)))
            for row in group.tables:
                blocks.append(
                    (
                        "table",
                        _format_table_block(row, lang, style, digest.org_slug),
                    )
                )
    return blocks


def _pack_parts(
    blocks: List[Tuple[BlockKind, str]],
    char_limit: int,
    max_parts: int,
) -> Tuple[List[str], int]:
    table_included = 0
    parts: List[str] = []
    current: List[str] = []
    current_len = 0

    def flush() -> None:
        nonlocal current, current_len
        if not current:
            return
        text_parts: List[str] = []
        for item in current:
            if item == LANG_SEPARATOR:
                if text_parts:
                    text_parts.append(LANG_SEPARATOR)
            else:
                text_parts.append(item)
        body: List[str] = []
        for segment in text_parts:
            if segment == LANG_SEPARATOR:
                if body:
                    body.append(LANG_SEPARATOR)
            else:
                body.append(segment)
        parts.append("\n".join(p for p in body if p != LANG_SEPARATOR))
        current = []
        current_len = 0

    for kind, text in blocks:
        is_separator = text == LANG_SEPARATOR
        if is_separator:
            extra = len(LANG_SEPARATOR) if current else 0
        else:
            extra = len(text) + (1 if current else 0)
        if current and current_len + extra > char_limit:
            flush()
            if len(parts) >= max_parts:
                break
        if is_separator:
            if current:
                current.append(LANG_SEPARATOR)
                current_len += len(LANG_SEPARATOR)
            continue
        if kind == "table":
            table_included += 1
        if len(parts) >= max_parts:
            break
        current.append(text)
        current_len += len(text) + (1 if len(current) > 1 else 0)

    flush()
    return parts[:max_parts], table_included


def render_open_seat_digest(
    digest: OpenSeatDigest,
    *,
    languages: List[str],
    style: RenderStyle = "whatsapp",
    char_limit: int = DEFAULT_CHAR_LIMIT,
    max_parts: int = MAX_PARTS,
    test_prefix: bool = False,
) -> List[str]:
    if digest.is_empty or not languages:
        return []

    multivenue = len(digest.venue_groups) > 1
    sections = [
        _language_section(digest, lang, style, multivenue) for lang in languages
    ]
    combined = LANG_SEPARATOR.join(sections) if len(sections) > 1 else sections[0]
    if test_prefix:
        combined = f"{DIGEST_STRINGS[languages[0]]['test_prefix']}{combined}"

    if len(combined) <= char_limit:
        return [combined]

    blocks = _build_atomic_blocks(digest, languages, style)
    table_total = sum(
        len(g.tables) * len(languages) for g in digest.venue_groups
    )
    parts, included = _pack_parts(blocks, char_limit, max_parts)
    if test_prefix and parts:
        parts[0] = f"{DIGEST_STRINGS[languages[0]]['test_prefix']}{parts[0]}"

    omitted = table_total - included
    if omitted > 0:
        overflow_lang = languages[0]
        overflow = open_seat_overflow(
            overflow_lang,
            omitted,
            _org_nights_url(digest.org_slug, overflow_lang),
        )
        if len(parts) >= max_parts:
            parts[-1] = overflow
        elif parts and len(parts[-1]) + 2 + len(overflow) <= char_limit:
            parts[-1] = f"{parts[-1]}\n{overflow}"
        else:
            parts.append(overflow)
    return parts[:max_parts]