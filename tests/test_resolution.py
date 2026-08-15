from pathlib import Path

from md_link_checker.resolution import (
    extract_heading_slugs,
    resolve_local_path,
    slugify_heading,
    split_target_fragment,
    validate_anchor,
)


def test_split_target_fragment_plain_path():
    assert split_target_fragment("./setup.md") == ("./setup.md", None)


def test_split_target_fragment_with_fragment():
    assert split_target_fragment("/docs/setup.md#install") == ("/docs/setup.md", "install")


def test_split_target_fragment_file_uri():
    path_part, fragment = split_target_fragment("file:///abs/path.md#section")
    assert path_part == "/abs/path.md"
    assert fragment == "section"


def test_resolve_relative_path_against_source_file_dir(tmp_path):
    source = tmp_path / "docs" / "guide.md"
    source.parent.mkdir(parents=True)
    resolved = resolve_local_path("../setup.md", source, tmp_path)
    assert resolved == (tmp_path / "setup.md").resolve()


def test_resolve_root_relative_path_against_scan_root(tmp_path):
    source = tmp_path / "docs" / "guide.md"
    source.parent.mkdir(parents=True)
    resolved = resolve_local_path("/setup.md", source, tmp_path)
    assert resolved == (tmp_path / "setup.md").resolve()


def test_split_target_fragment_file_uri_relative_path():
    path_part, fragment = split_target_fragment("file://notes.md#section")
    assert path_part == "notes.md"
    assert fragment == "section"


def test_split_target_fragment_file_uri_relative_encoded_path():
    path_part, fragment = split_target_fragment("file://my%20notes.md#section-title")
    assert path_part == "my%20notes.md"
    assert fragment == "section-title"


def test_resolve_local_path_decodes_percent_encoded_space(tmp_path):
    source = tmp_path / "docs" / "guide.md"
    source.parent.mkdir(parents=True)
    resolved = resolve_local_path("my%20notes.md", source, tmp_path)
    assert resolved == (tmp_path / "docs" / "my notes.md").resolve()


def test_resolve_local_path_decodes_percent_encoded_root_relative(tmp_path):
    source = tmp_path / "docs" / "guide.md"
    source.parent.mkdir(parents=True)
    resolved = resolve_local_path("/my%20notes.md", source, tmp_path)
    assert resolved == (tmp_path / "my notes.md").resolve()


def test_slugify_heading_basic():
    assert slugify_heading("Installation Guide") == "installation-guide"


def test_slugify_heading_strips_punctuation():
    assert slugify_heading("Setup & Config!") == "setup--config"


def test_extract_heading_slugs_deduplicates(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("# Setup\n## Setup\n### Setup\n", encoding="utf-8")

    slugs = extract_heading_slugs(f)

    assert slugs == {"setup", "setup-1", "setup-2"}


def test_extract_heading_slugs_ignores_headings_in_code_block(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("# Real\n\n```\n# Not A Heading\n```\n", encoding="utf-8")

    slugs = extract_heading_slugs(f)

    assert slugs == {"real"}


def test_extract_heading_slugs_includes_html_anchor_id(tmp_path):
    f = tmp_path / "a.md"
    f.write_text('<a id="create-migrations"></a>\n\n# Migrations\n', encoding="utf-8")

    slugs = extract_heading_slugs(f)

    assert slugs == {"create-migrations", "migrations"}


def test_extract_heading_slugs_includes_html_anchor_name(tmp_path):
    f = tmp_path / "a.md"
    f.write_text('<a name="legacy-anchor"></a>\n', encoding="utf-8")

    slugs = extract_heading_slugs(f)

    assert slugs == {"legacy-anchor"}


def test_extract_heading_slugs_includes_multiline_html_anchor_id(tmp_path):
    f = tmp_path / "a.md"
    f.write_text('<a\n  id="url-value"\n></a>\n\n## Some Heading\n', encoding="utf-8")

    slugs = extract_heading_slugs(f)

    assert slugs == {"url-value", "some-heading"}


def test_extract_heading_slugs_ignores_html_id_in_code_block(tmp_path):
    f = tmp_path / "a.md"
    f.write_text('```\n<a id="not-real"></a>\n```\n', encoding="utf-8")

    slugs = extract_heading_slugs(f)

    assert slugs == set()


def test_validate_anchor():
    assert validate_anchor("setup", {"setup", "install"}) is True
    assert validate_anchor("missing", {"setup", "install"}) is False


def test_validate_anchor_decodes_percent_encoded_cyrillic_fragment():
    heading_slugs = {"заголовок-раздела"}
    encoded = "%D0%B7%D0%B0%D0%B3%D0%BE%D0%BB%D0%BE%D0%B2%D0%BE%D0%BA-%D1%80%D0%B0%D0%B7%D0%B4%D0%B5%D0%BB%D0%B0"
    assert validate_anchor(encoded, heading_slugs) is True


def test_extract_and_validate_anchor_roundtrip_for_cyrillic_heading(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("# Заголовок Раздела\n", encoding="utf-8")

    slugs = extract_heading_slugs(f)

    assert validate_anchor("%D0%B7%D0%B0%D0%B3%D0%BE%D0%BB%D0%BE%D0%B2%D0%BE%D0%BA-%D1%80%D0%B0%D0%B7%D0%B4%D0%B5%D0%BB%D0%B0", slugs) is True
