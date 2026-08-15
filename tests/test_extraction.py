from pathlib import Path

from md_link_checker.extraction import extract_links


def test_extracts_inline_link(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("See the [install guide](./install.md) for details.\n", encoding="utf-8")

    links, error = extract_links(f)

    assert error is None
    assert len(links) == 1
    assert links[0].text == "install guide"
    assert links[0].target == "./install.md"
    assert links[0].line == 1
    assert links[0].file == f


def test_extracts_inline_link_with_title(tmp_path):
    f = tmp_path / "a.md"
    f.write_text('[docs](https://example.com "Example Docs")\n', encoding="utf-8")

    links, _ = extract_links(f)

    assert len(links) == 1
    assert links[0].target == "https://example.com"


def test_extracts_reference_style_link(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("Some text [ref link][1]\n\n[1]: https://example.com/page\n", encoding="utf-8")

    links, _ = extract_links(f)

    targets = {link.target for link in links}
    assert "https://example.com/page" in targets


def test_ignores_links_in_fenced_code_block(tmp_path):
    f = tmp_path / "a.md"
    f.write_text(
        "Real: [ok](./ok.md)\n\n```\n[fake](./fake.md)\n```\n\nAfter: [after](./after.md)\n",
        encoding="utf-8",
    )

    links, _ = extract_links(f)

    targets = {link.target for link in links}
    assert targets == {"./ok.md", "./after.md"}


def test_ignores_links_in_inline_code_span(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("Use `[not a link](./fake.md)` in prose. Real: [real](./real.md)\n", encoding="utf-8")

    links, _ = extract_links(f)

    targets = {link.target for link in links}
    assert targets == {"./real.md"}


def test_multiple_links_report_correct_line_numbers(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("line one\n[a](./a.md)\nline three\n[b](./b.md)\n", encoding="utf-8")

    links, _ = extract_links(f)

    by_target = {link.target: link.line for link in links}
    assert by_target["./a.md"] == 2
    assert by_target["./b.md"] == 4


def test_unreadable_file_returns_error(tmp_path):
    missing = tmp_path / "does_not_exist.md"

    links, error = extract_links(missing)

    assert links == []
    assert error is not None
