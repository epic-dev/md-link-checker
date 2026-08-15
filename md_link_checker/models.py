from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class LinkType(str, Enum):
    EXTERNAL = "external"
    LOCAL = "local"
    ANCHOR = "anchor"
    IGNORED = "ignored"


class LinkStatus(str, Enum):
    OK = "ok"
    BROKEN = "broken"
    UNKNOWN = "unknown"


@dataclass
class ExtractedLink:
    file: Path
    line: int
    text: str
    target: str


@dataclass
class LinkRecord:
    file: Path
    line: int
    text: str
    target: str
    type: LinkType
    status: LinkStatus
    reason: str = ""
