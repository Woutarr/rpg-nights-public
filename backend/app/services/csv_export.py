"""Shared CSV export helpers (UTF-8 BOM for Excel)."""
from __future__ import annotations

import csv
import io
from typing import Iterable, Sequence


def rows_to_csv_bytes(
    header: Sequence[str],
    rows: Iterable[Sequence[str | int | float | bool | None]],
) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(list(header))
    for row in rows:
        writer.writerow(
            [
                "" if cell is None else ("true" if cell is True else "false" if cell is False else str(cell))
                for cell in row
            ]
        )
    return "\ufeff".encode("utf-8") + buf.getvalue().encode("utf-8")