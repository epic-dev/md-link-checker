# Change Request 2: More anchor-link bugs

## Summary
Two more cases where correct links are misreported.

## Current behavior
1. An `<a id="...">`/`<a name="...">` tag only counts as a valid anchor target when the
   whole opening tag (including the `id`/`name` attribute) sits on one physical line. An
   anchor whose id attribute is genuinely present, just wrapped onto its own line, is
   invisible to the checker and the link is reported broken.
2. A `file://` link written with a relative path (two slashes, no leading `/` — e.g.
   `file://notes.md`) gets its filename swallowed into the URL's netloc instead of its
   path. Without a fragment this silently resolves to the containing directory and is
   (wrongly) reported `ok`; with a `#fragment` it's reported `broken` even though the file
   and heading both exist.

## Expected behavior
1. `id`/`name` attributes should be picked up regardless of how the `<a>` tag is
   formatted/wrapped across lines — presence of the attribute anywhere in the tag is what
   makes the anchor navigable, not which line it's on.
2. `file://relative.md#fragment` (and encoded variants like `file://my%20notes.md#section`)
   should resolve the same way a plain relative link would, and validate its fragment
   against the actual target file — not silently fall back to the parent directory.

## Steps to reproduce

1. **Multi-line `<a>` tag** — split an anchor tag's `id` attribute onto its own line:
   ```md
   <a
     id="url-value"
   ></a>

   ## Some Heading
   ```
   Link to it with `[link_text](target.md#url-value)`. `extract_heading_slugs`
   (`md_link_checker/resolution.py:35`) calls `text.splitlines()` and runs `_HTML_ID_RE`
   (`md_link_checker/resolution.py:9`) against each line individually
   (`md_link_checker/resolution.py:44,54`). Since `<a` and `id="url-value"` are on different
   lines, the regex never matches on either line, `url-value` is never added to
   `explicit_ids`, and the link is reported `broken`, reason `"heading not found"` — even
   though the id attribute is real and the anchor works in any renderer.

2. **`file://` with a relative (non-triple-slash) path** — link to a real file with
   `[doc](file://my%20notes.md#section-title)` where `my notes.md` exists alongside the
   linking file and contains `# Section Title`. `split_target_fragment`
   (`md_link_checker/resolution.py:12`) runs `urlsplit(target)` for any `file://` target and
   returns `parsed.path`. `urlsplit` treats everything between `//` and the next `/` as the
   *netloc*, not the path — so for `file://my%20notes.md#section-title` it returns
   `netloc='my%20notes.md'`, `path=''`. `resolve_local_path` (`md_link_checker/resolution.py:22`)
   then resolves the empty path as `source_file.parent`, i.e. the containing directory. A
   directory always `.exists()`, so:
   - with no fragment, the link is reported `ok` even though the actual target
     (`my notes.md`) was never checked — a silent false positive;
   - with a fragment, `extract_heading_slugs` (`md_link_checker/resolution.py:35`) calls
     `.read_text()` on the directory, hits `IsADirectoryError` (a subclass of `OSError`),
     the `except (OSError, UnicodeDecodeError)` at `md_link_checker/resolution.py:38` swallows
     it and returns an empty slug set, and the link is reported `broken`, reason
     `"heading not found"`.
   Only the proper triple-slash form (`file:///my%20notes.md#section-title`, which
   `urlsplit` parses with an empty netloc and the filename in `path`) resolves correctly
   today.

## Fix

1. In `extract_heading_slugs`, don't run `_HTML_ID_RE` line-by-line. Either run it once
   against the whole file text (with `re.DOTALL` so `<a ...>` can span multiple lines,
   guarding against `>` inside quoted attribute values), or first normalize/join tag
   fragments before scanning. Keep the code-fence skipping behavior for headings; raw HTML
   anchors aren't typically fenced, but decide whether id/name attributes inside a fenced
   block should still be excluded (probably yes, to match heading handling).
2. In `split_target_fragment`, stop relying on `urlsplit`'s netloc/path split for `file://`
   targets with a relative path. After stripping the `file://` prefix, treat everything up
   to the first literal `#` as the path (same approach already used for plain `local`
   targets), regardless of whether the remainder starts with `/`. This makes
   `file://notes.md`, `file://./notes.md`, and `file:///abs/notes.md` all resolve
   consistently, and lets the existing `resolve_local_path`/`unquote` handling take it from
   there.

## Notes

- Both bugs share a root cause with items already fixed in `change-request-1.md`: the
  anchor/`file://` handling was patched for the common cases (single-line `<a id="...">`,
  triple-slash `file://`) but not for reasonable variations authors actually write.
- The `file://` netloc bug's no-fragment case (silently resolving to the parent directory
  and reporting `ok`) is arguably worse than the fragment case, since it's a false positive
  that never surfaces without `-v`/`--verbose` — worth a regression test that asserts the
  *resolved path* points at the actual file, not just that `.exists()` is true.
- A fixture pair (multi-line `<a id>` tag + heading, and a `file://relative.md#fragment`
  link) should be added under `fixtures/` alongside the existing anchor/encoding cases from
  change request 1.
