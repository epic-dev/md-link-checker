from __future__ import annotations

import re

from .models import LinkType

_EXTERNAL_RE = re.compile(r'^https?://', re.IGNORECASE)
_SCHEME_RE = re.compile(r'^[a-zA-Z][a-zA-Z0-9+.-]*:')


def classify_link(target: str) -> LinkType:
    target = target.strip()
    if _EXTERNAL_RE.match(target):
        return LinkType.EXTERNAL
    if target.startswith("#"):
        return LinkType.ANCHOR
    if target.startswith("file://"):
        return LinkType.LOCAL
    if _SCHEME_RE.match(target):
        return LinkType.IGNORED
    return LinkType.LOCAL
