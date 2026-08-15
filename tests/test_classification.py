import pytest

from md_link_checker.classification import classify_link
from md_link_checker.models import LinkType


@pytest.mark.parametrize("target", ["http://example.com", "https://example.com/docs"])
def test_classifies_external(target):
    assert classify_link(target) == LinkType.EXTERNAL


@pytest.mark.parametrize(
    "target",
    ["../guide.md", "./setup.md", "images/pic.png", "/docs/setup.md#install", "file:///abs/path.md"],
)
def test_classifies_local(target):
    assert classify_link(target) == LinkType.LOCAL


def test_classifies_anchor():
    assert classify_link("#installation") == LinkType.ANCHOR


@pytest.mark.parametrize("target", ["mailto:hi@example.com", "tel:+15551234567", "ftp://files.example.com/x"])
def test_classifies_ignored(target):
    assert classify_link(target) == LinkType.IGNORED
