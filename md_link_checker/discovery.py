from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class DiscoveryResult:
    files: list[Path] = field(default_factory=list)
    skipped: list[tuple[Path, str]] = field(default_factory=list)


def discover_markdown_files(root: Path, exclude_patterns: list[str]) -> DiscoveryResult:
    result = DiscoveryResult()

    def is_excluded(name: str) -> bool:
        return any(fnmatch.fnmatch(name, pattern) for pattern in exclude_patterns)

    def on_error(err: OSError) -> None:
        result.skipped.append((Path(err.filename), str(err)))

    for dirpath, dirnames, filenames in os.walk(root, onerror=on_error):
        dirnames[:] = [d for d in dirnames if not is_excluded(d)]
        for filename in filenames:
            if not filename.endswith((".md", ".markdown")):
                continue
            path = Path(dirpath) / filename
            if os.access(path, os.R_OK):
                result.files.append(path)
            else:
                result.skipped.append((path, "permission denied"))

    result.files.sort()
    return result
