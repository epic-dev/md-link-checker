from pathlib import Path

from md_link_checker.models import ExtractedLink, LinkRecord, LinkStatus, LinkType


def test_extracted_link_fields():
    link = ExtractedLink(file=Path("README.md"), line=3, text="Home", target="./x.md")
    assert link.file == Path("README.md")
    assert link.line == 3
    assert link.text == "Home"
    assert link.target == "./x.md"


def test_link_record_default_reason_is_empty():
    record = LinkRecord(
        file=Path("README.md"), line=3, text="Home", target="./x.md",
        type=LinkType.LOCAL, status=LinkStatus.OK,
    )
    assert record.reason == ""


def test_link_type_values():
    assert LinkType.EXTERNAL.value == "external"
    assert LinkType.LOCAL.value == "local"
    assert LinkType.ANCHOR.value == "anchor"
    assert LinkType.IGNORED.value == "ignored"


def test_link_status_values():
    assert LinkStatus.OK.value == "ok"
    assert LinkStatus.BROKEN.value == "broken"
    assert LinkStatus.UNKNOWN.value == "unknown"
