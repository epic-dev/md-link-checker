from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .classification import classify_link
from .discovery import discover_markdown_files
from .external import ExternalCheckResult, check_urls
from .extraction import extract_links
from .models import LinkRecord, LinkStatus, LinkType
from .report import export_results, render_summary, render_table
from .resolution import (
    extract_heading_slugs,
    resolve_local_path,
    split_target_fragment,
    validate_anchor,
)

DEFAULT_EXCLUDES = [".git", "node_modules"]


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="md-link-checker")
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=5)
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--exclude", action="append", default=None)
    parser.add_argument("--output")
    parser.add_argument("--no-external", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    scan_root = Path(args.path).resolve()
    if not scan_root.is_dir():
        print(f"error: {args.path} is not a directory", file=sys.stderr)
        return 2

    output_path: Path | None = None
    if args.output:
        output_path = Path(args.output)
        if output_path.suffix.lower() not in (".json", ".csv"):
            print(f"error: unsupported --output extension: {output_path.suffix}", file=sys.stderr)
            return 2

    excludes = args.exclude if args.exclude else list(DEFAULT_EXCLUDES)

    try:
        return _run(scan_root, excludes, args, output_path)
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


def _run(scan_root: Path, excludes: list[str], args: argparse.Namespace, output_path: Path | None) -> int:
    discovery = discover_markdown_files(scan_root, excludes)

    all_links = []
    for file_path in discovery.files:
        links, error = extract_links(file_path)
        if error:
            discovery.skipped.append((file_path, error))
            continue
        all_links.extend(links)

    for path, reason in discovery.skipped:
        print(f"warning: skipping {path}: {reason}", file=sys.stderr)

    heading_cache: dict[Path, set[str]] = {}

    def get_heading_slugs(path: Path) -> set[str]:
        if path not in heading_cache:
            heading_cache[path] = extract_heading_slugs(path)
        return heading_cache[path]

    records: list[LinkRecord] = []
    external_targets: list[str] = []
    ignored_count = 0

    for link in all_links:
        link_type = classify_link(link.target)

        if link_type == LinkType.IGNORED:
            ignored_count += 1
            continue

        if link_type == LinkType.EXTERNAL:
            if args.no_external:
                continue
            external_targets.append(link.target)
            records.append(LinkRecord(
                file=link.file, line=link.line, text=link.text, target=link.target,
                type=link_type, status=LinkStatus.OK, reason="",
            ))
            continue

        if link_type == LinkType.ANCHOR:
            slugs = get_heading_slugs(link.file)
            fragment = link.target[1:]
            ok = validate_anchor(fragment, slugs)
            records.append(LinkRecord(
                file=link.file, line=link.line, text=link.text, target=link.target, type=link_type,
                status=LinkStatus.OK if ok else LinkStatus.BROKEN,
                reason="" if ok else "heading not found",
            ))
            continue

        # local
        path_part, fragment = split_target_fragment(link.target)
        resolved = resolve_local_path(path_part, link.file, scan_root)
        if not resolved.exists():
            records.append(LinkRecord(
                file=link.file, line=link.line, text=link.text, target=link.target, type=link_type,
                status=LinkStatus.BROKEN, reason="file not found",
            ))
            continue
        if fragment:
            slugs = get_heading_slugs(resolved)
            ok = validate_anchor(fragment, slugs)
            records.append(LinkRecord(
                file=link.file, line=link.line, text=link.text, target=link.target, type=link_type,
                status=LinkStatus.OK if ok else LinkStatus.BROKEN,
                reason="" if ok else "heading not found",
            ))
        else:
            records.append(LinkRecord(
                file=link.file, line=link.line, text=link.text, target=link.target,
                type=link_type, status=LinkStatus.OK, reason="",
            ))

    external_results: dict[str, ExternalCheckResult] = {}
    if external_targets:
        try:
            check_urls(external_targets, args.timeout, args.retries, args.concurrency, results=external_results)
        except KeyboardInterrupt:
            _apply_external_results(records, external_results)
            _finalize(records, discovery, scan_root, args, output_path, ignored_count)
            print("\ninterrupted", file=sys.stderr)
            return 130

    _apply_external_results(records, external_results)

    return _finalize(records, discovery, scan_root, args, output_path, ignored_count)


def _apply_external_results(records: list[LinkRecord], external_results: dict[str, ExternalCheckResult]) -> None:
    for record in records:
        if record.type != LinkType.EXTERNAL:
            continue
        result = external_results.get(record.target)
        if result is None:
            continue
        if result.ok:
            record.status = LinkStatus.OK
        elif result.unknown:
            record.status = LinkStatus.UNKNOWN
        else:
            record.status = LinkStatus.BROKEN
        record.reason = result.reason


def _finalize(
    records: list[LinkRecord],
    discovery,
    scan_root: Path,
    args: argparse.Namespace,
    output_path: Path | None,
    ignored_count: int,
) -> int:
    render_table(records, scan_root, args.verbose)
    links_checked = len(records)
    links_broken = sum(1 for r in records if r.status == LinkStatus.BROKEN)
    links_unknown = sum(1 for r in records if r.status == LinkStatus.UNKNOWN)
    summary = render_summary(
        len(discovery.files), len(discovery.skipped), links_checked, links_broken, links_unknown, ignored_count,
    )
    print(summary)
    if output_path:
        export_results(records, scan_root, output_path, args.verbose)
    return 1 if links_broken > 0 else 0


def cli_main() -> None:
    sys.exit(main())


if __name__ == "__main__":
    cli_main()
