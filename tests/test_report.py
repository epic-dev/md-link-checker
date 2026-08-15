import csv
import io
import json
from pathlib import Path

import pytest
from rich.console import Console

from md_link_checker.models import LinkRecord, LinkStatus, LinkType
from md_link_checker.report import export_results, render_summary, render_table


def _record(scan_root: Path, status: LinkStatus) -> LinkRecord:
    return LinkRecord(
        file=scan_root / "docs" / "setup.md", line=12, text="Install guide",
        target="./missing.md", type=LinkType.LOCAL, status=status,
        reason="" if status == LinkStatus.OK else "file not found",
    )


def test_render_table_shows_only_broken_by_default(tmp_path):
    records = [_record(tmp_path, LinkStatus.OK), _record(tmp_path, LinkStatus.BROKEN)]
    console = Console(file=io.StringIO(), width=200)

    render_table(records, tmp_path, verbose=False, console=console)

    output = console.file.getvalue()
    assert "missing.md" in output
    assert output.count("missing.md") == 1


def test_render_table_shows_unknown_by_default(tmp_path):
    records = [_record(tmp_path, LinkStatus.OK), _record(tmp_path, LinkStatus.UNKNOWN)]
    console = Console(file=io.StringIO(), width=200)

    render_table(records, tmp_path, verbose=False, console=console)

    output = console.file.getvalue()
    assert "missing.md" in output
    assert output.count("missing.md") == 1


def test_render_table_shows_all_when_verbose(tmp_path):
    records = [_record(tmp_path, LinkStatus.OK), _record(tmp_path, LinkStatus.BROKEN)]
    console = Console(file=io.StringIO(), width=200)

    render_table(records, tmp_path, verbose=True, console=console)

    output = console.file.getvalue()
    assert output.count("missing.md") == 2


def test_render_summary_format():
    summary = render_summary(
        files_scanned=42, files_skipped=2, links_checked=187,
        links_broken=5, links_unknown=1, links_ignored=3,
    )
    assert summary == "Scanned 42 files (2 skipped) — 187 links checked, 5 broken, 1 unknown, 3 ignored"


def test_export_json(tmp_path):
    records = [_record(tmp_path, LinkStatus.BROKEN)]
    out = tmp_path / "results.json"

    export_results(records, tmp_path, out, verbose=False)

    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data) == 1
    assert data[0]["url"] == "./missing.md"
    assert data[0]["status"] == "broken"


def test_export_json_includes_unknown(tmp_path):
    records = [_record(tmp_path, LinkStatus.UNKNOWN)]
    out = tmp_path / "results.json"

    export_results(records, tmp_path, out, verbose=False)

    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data) == 1
    assert data[0]["status"] == "unknown"


def test_export_csv(tmp_path):
    records = [_record(tmp_path, LinkStatus.BROKEN)]
    out = tmp_path / "results.csv"

    export_results(records, tmp_path, out, verbose=False)

    with out.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]["url"] == "./missing.md"


def test_export_rejects_unsupported_extension(tmp_path):
    records = [_record(tmp_path, LinkStatus.BROKEN)]
    out = tmp_path / "results.txt"

    with pytest.raises(ValueError):
        export_results(records, tmp_path, out, verbose=False)
