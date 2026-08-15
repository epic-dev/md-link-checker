from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

_HEADING_RE = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
_SLUG_STRIP_RE = re.compile(r'[^\w\- ]')
_HTML_ID_RE = re.compile(r'<[a-zA-Z][\w-]*\b[^>]*\b(?:id|name)=["\']([^"\']+)["\']')


def split_target_fragment(target: str) -> tuple[str, str | None]:
    if target.startswith("file://"):
        target = target[len("file://"):]
    if "#" in target:
        path_part, _, fragment = target.partition("#")
        return path_part, (fragment or None)
    return target, None


def resolve_local_path(path_part: str, source_file: Path, scan_root: Path) -> Path:
    path_part = unquote(path_part)
    if path_part.startswith("/"):
        return (scan_root / path_part.lstrip("/")).resolve()
    return (source_file.parent / path_part).resolve()


def slugify_heading(heading_text: str) -> str:
    text = heading_text.strip().lower()
    text = _SLUG_STRIP_RE.sub("", text)
    return text.replace(" ", "-")


def extract_heading_slugs(file_path: Path) -> set[str]:
    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return set()

    raw_slugs: list[str] = []
    kept_lines: list[str] = []
    in_code_block = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code_block = not in_code_block
            kept_lines.append("")
            continue
        if in_code_block:
            kept_lines.append("")
            continue
        match = _HEADING_RE.match(line)
        if match:
            raw_slugs.append(slugify_heading(match.group(2)))
        kept_lines.append(line)

    # Join (rather than scan per-line) so an <a id="..."> tag whose attributes
    # are wrapped onto their own line is still recognized.
    explicit_ids = set(_HTML_ID_RE.findall("\n".join(kept_lines)))

    counts: dict[str, int] = {}
    deduped: set[str] = set()
    for slug in raw_slugs:
        count = counts.get(slug, 0)
        counts[slug] = count + 1
        deduped.add(slug if count == 0 else f"{slug}-{count}")
    return deduped | explicit_ids


def validate_anchor(fragment: str, heading_slugs: set[str]) -> bool:
    return unquote(fragment) in heading_slugs
