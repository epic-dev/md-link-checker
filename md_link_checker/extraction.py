from __future__ import annotations

import re
from pathlib import Path

from .models import ExtractedLink

_INLINE_LINK_RE = re.compile(r'\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
_REFERENCE_LINK_RE = re.compile(r'^\s*\[([^\]]+)\]:\s*(\S+)\s*$')
_CODE_SPAN_RE = re.compile(r'`[^`]*`')
_FENCE_RE = re.compile(r'^\s*(```|~~~)')


def extract_links(file_path: Path) -> tuple[list[ExtractedLink], str | None]:
    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [], str(e)

    links: list[ExtractedLink] = []
    in_code_block = False

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        if _FENCE_RE.match(raw_line):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue

        line = _CODE_SPAN_RE.sub("", raw_line)

        for match in _INLINE_LINK_RE.finditer(line):
            link_text, target = match.group(1), match.group(2)
            links.append(ExtractedLink(file=file_path, line=lineno, text=link_text, target=target))

        ref_match = _REFERENCE_LINK_RE.match(line)
        if ref_match:
            link_text, target = ref_match.group(1), ref_match.group(2)
            links.append(ExtractedLink(file=file_path, line=lineno, text=link_text, target=target))

    return links, None
