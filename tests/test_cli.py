import os
import sys
from pathlib import Path

import pytest

from md_link_checker.cli import main


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_exit_0_when_no_broken_links(tmp_path, capsys):
    _write(tmp_path / "README.md", "# Home\n\n[Setup](./setup.md)\n")
    _write(tmp_path / "setup.md", "# Setup\n")

    code = main([str(tmp_path), "--no-external"])

    assert code == 0
    out = capsys.readouterr().out
    assert "0 broken" in out


def test_exit_1_when_broken_local_link(tmp_path, capsys):
    _write(tmp_path / "README.md", "# Home\n\n[Missing](./missing.md)\n")

    code = main([str(tmp_path), "--no-external"])

    assert code == 1
    out = capsys.readouterr().out
    assert "missing.md" in out
    assert "1 broken" in out


def test_exit_1_when_broken_anchor(tmp_path, capsys):
    _write(tmp_path / "README.md", "# Home\n\n[Bad anchor](#nope)\n")

    code = main([str(tmp_path), "--no-external"])

    assert code == 1
    out = capsys.readouterr().out
    assert "heading not found" in out


def test_anchor_resolves_against_html_id_not_just_headings(tmp_path, capsys):
    _write(
        tmp_path / "README.md",
        '<a id="create-migrations"></a>\n\nSome content.\n\n[Migrations](#create-migrations)\n',
    )

    code = main([str(tmp_path), "--no-external"])

    assert code == 0
    out = capsys.readouterr().out
    assert "0 broken" in out


def test_local_link_with_percent_encoded_path_resolves(tmp_path, capsys):
    _write(tmp_path / "README.md", "# Home\n\n[Notes](my%20notes.md)\n")
    _write(tmp_path / "my notes.md", "# Notes\n")

    code = main([str(tmp_path), "--no-external"])

    assert code == 0
    out = capsys.readouterr().out
    assert "0 broken" in out


def test_exit_2_for_nonexistent_path(capsys):
    code = main(["/definitely/does/not/exist"])

    assert code == 2
    err = capsys.readouterr().err
    assert "not a directory" in err


def test_exit_2_for_unsupported_output_extension(tmp_path):
    _write(tmp_path / "README.md", "# Home\n")

    code = main([str(tmp_path), "--no-external", "--output", str(tmp_path / "out.txt")])

    assert code == 2


def test_verbose_shows_ok_links(tmp_path, capsys):
    _write(tmp_path / "README.md", "# Home\n\n[Setup](./setup.md)\n")
    _write(tmp_path / "setup.md", "# Setup\n")

    code = main([str(tmp_path), "--no-external", "-v"])

    assert code == 0
    out = capsys.readouterr().out
    assert "setup.md" in out


def test_external_link_checked(tmp_path, capsys, requests_mock):
    requests_mock.head("https://example.com/broken", status_code=404)
    _write(tmp_path / "README.md", "# Home\n\n[Bad](https://example.com/broken)\n")

    code = main([str(tmp_path)])

    assert code == 1
    out = capsys.readouterr().out
    assert "404" in out


def test_external_link_403_is_unknown_and_does_not_fail_run(tmp_path, capsys, requests_mock):
    requests_mock.head("https://example.com/forbidden", status_code=403)
    _write(tmp_path / "README.md", "# Home\n\n[Blocked](https://example.com/forbidden)\n")

    code = main([str(tmp_path)])

    assert code == 0
    out = capsys.readouterr().out
    assert "unknown" in out
    assert "403" in out
    assert "0 broken" in out
    assert "1 unknown" in out


def test_output_json_written(tmp_path):
    _write(tmp_path / "README.md", "# Home\n\n[Missing](./missing.md)\n")
    out_path = tmp_path / "results.json"

    code = main([str(tmp_path), "--no-external", "--output", str(out_path)])

    assert code == 1
    assert out_path.exists()


@pytest.mark.skipif(sys.platform == "win32" or os.geteuid() == 0, reason="permission bits unreliable on this platform/user")
def test_unreadable_file_logs_warning_and_is_skipped(tmp_path, capsys):
    _write(tmp_path / "README.md", "# Home\n")
    bad = tmp_path / "secret.md"
    _write(bad, "# Secret\n")
    bad.chmod(0o000)
    try:
        code = main([str(tmp_path), "--no-external"])
    finally:
        bad.chmod(0o644)

    assert code == 0
    err = capsys.readouterr().err
    assert "secret.md" in err
    assert "warning" in err.lower()
