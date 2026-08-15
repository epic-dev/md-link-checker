# md-link-checker — Spec

## Purpose

A Python CLI tool that scans a local directory tree for Markdown (`.md` / `.markdown`) files,
extracts all links, and reports broken ones: local file links that don't exist, anchor/heading
references that don't exist, and external URLs that don't respond with a successful status.

Intended for use as a one-off documentation audit and as a CI check (non-zero exit code on
broken links).

## Scope

- **In scope**: scanning a local directory (including nested subdirectories) for `.md`/`.markdown`
  files, extracting links, validating local file links, validating in-file/heading anchors, and
  checking external `http(s)` URLs for liveness.
- **Out of scope (v1)**: fetching remote directories over HTTP/git (e.g. a bare GitHub URL as the
  scan target). The tool only scans a local filesystem path. Remote scanning may be added later
  as a separate feature/spec.

## CLI

```
md-link-checker [PATH] [options]

PATH                    Directory to scan (default: current directory)

Options:
  --concurrency N         Max concurrent external link checks (default: 10)
  --timeout N              Per-request timeout in seconds (default: 5)
  --retries N              Retries for transient network errors on external checks (default: 1)
  --exclude PATTERN        Glob pattern to exclude (repeatable; default: .git, node_modules)
  --output PATH            Also write results to file; format inferred from extension (.json or .csv)
  --no-external            Skip external URL checks (validate local links/anchors only)
  -v, --verbose            Also list valid (ok) links, not just broken ones
```

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Scan completed, no broken links found |
| `1` | Scan completed, one or more broken links found |
| `2` | Usage or fatal setup error (invalid PATH, unsupported `--output` extension, etc.) |
| `130` | Interrupted by the user (`Ctrl+C`) during a scan |

## File discovery

- Recursively walk `PATH` for files matching `*.md` and `*.markdown`.
- Skip directories matching any `--exclude` pattern. Default excludes: `.git`, `node_modules`.
- If `PATH` does not exist or is not a directory, exit immediately with code `2` and a clear
  error message.

## Link extraction

- Parse each Markdown file for:
  - Inline links: `[text](url "optional title")`
  - Reference-style links: `[text]: url`
- Links inside fenced code blocks (` ``` `) and inline code spans (`` `code` ``) are ignored —
  they are examples, not real references.
- For each extracted link, record: source file path, line number, link text, and raw URL/target.

## Link classification

Each extracted target is classified into exactly one type:

| Type | Pattern | Example |
|---|---|---|
| `external` | starts with `http://` or `https://` | `https://example.com/docs` |
| `local` | relative path, root-relative path (`/...`), or `file://` URI, optionally with `#fragment` | `../guide.md`, `/docs/setup.md#install`, `file:///abs/path.md` |
| `anchor` | starts with `#` only | `#installation` |
| `ignored` | any other scheme (`mailto:`, `tel:`, etc.) | `mailto:hi@example.com` |

`ignored` links are not validated; they are counted separately in the summary.

## Local path resolution

- **Relative path** (e.g. `./setup.md`, `../guides/x.md`, `images/pic.png`): resolved relative
  to the directory containing the file that links to it (not the scan root, not the cwd).
- **Root-relative path** (leading `/`, e.g. `/docs/setup.md`): resolved relative to the scan
  root (`PATH`), not the OS filesystem root.
- **`file://` URI**: the path portion is extracted and resolved the same way as an
  absolute/root-relative path.
- A `local` link is **broken** if the resolved path does not exist on disk.

## Anchor / fragment validation

- Applies to `anchor` links (`#foo`, checked against the linking file itself) and to the
  `#fragment` portion of a `local` link (checked against the target file).
- The target file's Markdown headings (`# H1` .. `###### H6`) are extracted and slugified using
  GitHub's convention: lowercase, spaces → hyphens, strip characters that aren't
  letters/digits/hyphens/underscores, de-duplicate repeated slugs with a numeric suffix
  (`-1`, `-2`, ...).
- A fragment is **broken** if it does not match any slug generated from the target file's
  headings.

## External link validation

- Send an HTTP `HEAD` request first.
- If the `HEAD` request errors, times out, or returns `405`/`501` (method not
  supported/implemented), retry once with a `GET` request instead.
- A `2xx` final status is **ok**. Anything else (non-2xx status after fallback, or a network
  error/timeout persisting through `--retries`) is **broken**, with the reason recorded (status
  code, or error type such as `timeout` / `connection error`).
- Requests are made concurrently, bounded by `--concurrency`. Each request respects `--timeout`
  and is retried on transient network errors up to `--retries` times before being marked broken.
- The same URL appearing in multiple files is only requested once per run; the result is cached
  and reused for every occurrence.

## Output

### Console table

Grouped by file, one row per broken link (plus all links when `-v/--verbose` is passed):

| File | Line | Link Text | URL | Type | Status | Reason |
|---|---|---|---|---|---|---|
| `docs/setup.md` | 12 | Install guide | `./missing.md` | local | broken | file not found |
| `README.md` | 34 | API docs | `https://old-api.example.com` | external | broken | 404 |
| `README.md` | 40 | Home | `#nonexistent-heading` | anchor | broken | heading not found |

### Summary line

Printed after the table:

```
Scanned 42 files (2 skipped) — 187 links checked, 5 broken, 3 ignored
```

Includes: files scanned, files/directories skipped (unreadable), links checked, links broken,
links ignored (unsupported schemes).

### File export (`--output`)

- `--output results.json`: writes the full list of checked link records (or broken-only,
  matching what's shown in the table/verbose mode) as JSON.
- `--output results.csv`: same records as CSV, columns matching the console table.
- Any other extension is a usage error (exit code `2`) reported before any scanning starts.

## Error handling

The CLI must never crash with a raw traceback on expected failure modes:

- **Unreadable file or directory** (permission denied, decode/encoding error, broken symlink):
  log a warning with the path and reason, increment the skipped-files/directories counter in
  the summary, and continue scanning the rest of the tree.
- **Per-link network error** during an external check (DNS failure, connection refused,
  timeout, TLS error): the link is marked `broken` with the error as its reason; this does not
  stop the run.
- **Unhandled/unexpected exceptions** at the top level are caught, printed as a single clean
  error message (no raw traceback), and the process exits with code `2`.
- **`Ctrl+C` (SIGINT)**: in-flight external checks are cancelled, a partial summary is printed
  for whatever was completed so far, and the process exits with code `130`.

## Dependencies

- Python standard library (`argparse`, `pathlib`, `re`, `concurrent.futures` or `asyncio`) for
  core logic.
- `requests` for HTTP HEAD/GET checks.
- A table-rendering library (e.g. `rich` or `tabulate`) for console output.

## Out of scope / explicitly not handled (v1)

- Scanning a remote/HTTP directory or GitHub URL as the scan target (local filesystem only).
- Validating non-`http(s)` external schemes (`ftp://`, `mailto:`, `tel:`, etc.) — these are
  classified as `ignored` and reported as skipped, not checked.
- Images and other non-link Markdown syntax (e.g. `![alt](src)`) — only `[text](url)` and
  reference-style links are in scope.
