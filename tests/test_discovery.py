import os
import sys
from pathlib import Path

import pytest

from md_link_checker.discovery import discover_markdown_files


def _touch(path: Path, content: str = "# hi\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_finds_md_and_markdown_files_recursively(tmp_path):
    _touch(tmp_path / "README.md")
    _touch(tmp_path / "docs" / "guide.markdown")
    _touch(tmp_path / "docs" / "nested" / "deep.md")
    _touch(tmp_path / "notes.txt")

    result = discover_markdown_files(tmp_path, exclude_patterns=[])

    found = {p.relative_to(tmp_path) for p in result.files}
    assert found == {
        Path("README.md"),
        Path("docs/guide.markdown"),
        Path("docs/nested/deep.md"),
    }
    assert result.skipped == []


def test_excludes_directories_matching_pattern(tmp_path):
    _touch(tmp_path / "README.md")
    _touch(tmp_path / ".git" / "COMMIT_EDITMSG.md")
    _touch(tmp_path / "node_modules" / "pkg" / "readme.md")

    result = discover_markdown_files(tmp_path, exclude_patterns=[".git", "node_modules"])

    found = {p.relative_to(tmp_path) for p in result.files}
    assert found == {Path("README.md")}


def test_exclude_pattern_supports_globs(tmp_path):
    _touch(tmp_path / "build" / "out.md")
    _touch(tmp_path / "dist" / "out.md")
    _touch(tmp_path / "src" / "out.md")

    result = discover_markdown_files(tmp_path, exclude_patterns=["build", "dist"])

    found = {p.relative_to(tmp_path) for p in result.files}
    assert found == {Path("src/out.md")}


@pytest.mark.skipif(sys.platform == "win32" or os.geteuid() == 0, reason="permission bits unreliable on this platform/user")
def test_unreadable_file_is_skipped_with_reason(tmp_path):
    bad = tmp_path / "secret.md"
    _touch(bad)
    bad.chmod(0o000)
    try:
        result = discover_markdown_files(tmp_path, exclude_patterns=[])
    finally:
        bad.chmod(0o644)

    assert result.files == []
    assert len(result.skipped) == 1
    assert result.skipped[0][0] == bad
