# md-link-checker

Scans a directory tree of Markdown files and reports broken links: local file
references, in-page anchors/headings, and external `http(s)` URLs.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

This installs the `md-link-checker` command (via the `project.scripts` entry
point in `pyproject.toml`).

## Usage

```bash
md-link-checker [path] [options]
```

`path` defaults to the current directory. The tool recursively finds `.md`
files, extracts links from each, classifies them (local / anchor / external /
ignored), and validates them:

- **Local links** — resolved relative to the file that references them and
  checked for existence on disk.
- **Anchor links** (`#some-heading`, including the fragment on a local link)
  — checked against slugified headings in the target file.
- **External links** (`http://`, `https://`) — checked with real HTTP
  requests, concurrently.
- Other schemes (`mailto:`, `ftp:`, etc.) are ignored.

Exit code is `1` if any broken links were found, `0` otherwise.

### Options

| Flag | Default | Description |
|---|---|---|
| `path` | `.` | Root directory to scan |
| `--concurrency N` | `10` | Parallel external link checks |
| `--timeout N` | `5` | Per-request timeout (seconds) |
| `--retries N` | `1` | Retries for external link checks |
| `--exclude DIR` | `.git`, `node_modules` | Directory to exclude (repeatable) |
| `--output FILE` | — | Export results as `.json` or `.csv` |
| `--no-external` | off | Skip checking external URLs |
| `-v`, `--verbose` | off | Show OK links in addition to broken/unknown ones |

### Examples

```bash
# Scan the current directory
md-link-checker

# Scan docs/, skip external URL checks, exclude a build folder
md-link-checker docs/ --no-external --exclude dist

# Export a full report
md-link-checker . --output report.json -v
```

## Development

```bash
pip install -e ".[dev]"
pytest
```
