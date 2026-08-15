from __future__ import annotations

import csv
import json
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .models import LinkRecord, LinkStatus

_COLUMNS = ("File", "Line", "Link Text", "URL", "Type", "Status", "Reason")
_FIELDNAMES = ["file", "line", "link_text", "url", "type", "status", "reason"]


def _relative(path: Path, scan_root: Path) -> str:
    try:
        return str(path.relative_to(scan_root))
    except ValueError:
        return str(path)


def render_table(
    records: list[LinkRecord],
    scan_root: Path,
    verbose: bool,
    console: Console | None = None,
) -> None:
    console = console or Console()
    rows = records if verbose else [r for r in records if r.status != LinkStatus.OK]
    if not rows:
        return

    table = Table(show_header=True, header_style="bold")
    for col in _COLUMNS:
        table.add_column(col)
    for r in rows:
        table.add_row(
            _relative(r.file, scan_root), str(r.line), r.text, r.target,
            r.type.value, r.status.value, r.reason,
        )
    console.print(table)


def render_summary(
    files_scanned: int,
    files_skipped: int,
    links_checked: int,
    links_broken: int,
    links_unknown: int,
    links_ignored: int,
) -> str:
    return (
        f"Scanned {files_scanned} files ({files_skipped} skipped) — "
        f"{links_checked} links checked, {links_broken} broken, "
        f"{links_unknown} unknown, {links_ignored} ignored"
    )


def _record_row(record: LinkRecord, scan_root: Path) -> dict:
    return {
        "file": _relative(record.file, scan_root),
        "line": record.line,
        "link_text": record.text,
        "url": record.target,
        "type": record.type.value,
        "status": record.status.value,
        "reason": record.reason,
    }


def export_results(records: list[LinkRecord], scan_root: Path, output_path: Path, verbose: bool) -> None:
    suffix = output_path.suffix.lower()
    if suffix not in (".json", ".csv"):
        raise ValueError(f"unsupported output extension: {suffix}")

    rows = records if verbose else [r for r in records if r.status != LinkStatus.OK]
    data = [_record_row(r, scan_root) for r in rows]

    if suffix == ".json":
        output_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    else:
        with output_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=_FIELDNAMES)
            writer.writeheader()
            writer.writerows(data)
