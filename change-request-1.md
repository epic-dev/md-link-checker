# Change Request 1: Fix file path resolution bug

## Summary
Some of the correct links were identified as broken. 

## Current behavior
1. Anchor links were identified as broken, e.g. #create-migrations identified as broken
2. If external links return 403 Forbidden, mark then as 'unknown'
3. Some relative paths could be encoded (like with encodeURI) were identified as broken

## Expected behavior
1. e.g. #create-migrations is correct
2. 403 - unknown/forbidden
3. encoded paths should be decoded

## Steps to reproduce

1. **Anchor false positives** — create a doc with an HTML anchor instead of a heading:
   ```md
   <a id="create-migrations"></a>
   Some content here.

   See [migrations](#create-migrations).
   ```
   `extract_heading_slugs` (`md_link_checker/resolution.py:33`) only matches Markdown
   headings via `_HEADING_RE` (`^#{1,6}\s+...`) — it never scans for `<a id="...">` /
   `<a name="...">` tags, so `#create-migrations` is reported `broken`, reason
   `"heading not found"`.

2. **403 treated as broken** — link to a URL that returns `403 Forbidden` (e.g. some
   sites block HEAD/bot requests). `check_url` -> `_attempt` (`md_link_checker/external.py:26`)
   only treats `200 <= status < 300` as ok; everything else (`403`, `401`, `429`, ...)
   becomes `ExternalCheckResult(ok=False, reason="403")`, which `cli.py:_apply_external_results`
   maps straight to `LinkStatus.BROKEN`. `LinkStatus` (`md_link_checker/models.py:15`) only
   defines `OK` / `BROKEN` — there's no third state to distinguish "can't verify" from
   "actually broken".

3. **Encoded relative paths** — reference a file whose path needs escaping, e.g.
   `[doc](my%20notes.md)` pointing at a real file `my notes.md` in the same directory.
   `resolve_local_path` (`md_link_checker/resolution.py:21`) joins `path_part` onto
   `source_file.parent` with no `urllib.parse.unquote`, so it looks for a literal file
   named `my%20notes.md`, `resolved.exists()` is `False`, and the link is reported
   `broken`, reason `"file not found"`.

## Fix

1. Extend the anchor resolver in `resolution.py` to also collect `id`/`name` attributes
   from raw `<a ...>` (and ideally any element with an `id="..."`) tags found in the file
   text, not just Markdown heading slugs, and union them with the heading-derived slugs
   before calling `validate_anchor`.
2. Add `LinkStatus.UNKNOWN` to `models.py`. In `external.py`, treat specific status codes
   that don't indicate a genuinely dead link (403, and likely 401/429) as "unknown" rather
   than folding them into the generic `ok=False` broken path — `ExternalCheckResult` needs
   a way to signal this distinct from a hard failure. Wire the new status through
   `cli.py:_apply_external_results`, `report.py` (table rendering + CSV/JSON export), and
   the summary line in `render_summary`.
3. Decode percent-encoded path segments before filesystem resolution: apply
   `urllib.parse.unquote` to `path_part` in `resolve_local_path` (and in
   `split_target_fragment` for the `file://` case, which already goes through `urlsplit`
   but leaves the path encoded) so links like `my%20notes.md` resolve against the actual
   file `my notes.md` on disk.

## Notes

- Anchor slug generation (`slugify_heading`) mirrors GitHub's heading-slug algorithm but
  has no equivalent for explicit `id`/`name` attributes — those should be taken verbatim
  (no slugification) since authors write them exactly as referenced.
- `LinkStatus.UNKNOWN` should probably be excluded from the broken-count / exit-code logic
  in `cli.py:_finalize` (`links_broken`, return code `1 if links_broken > 0`) so a 403 no
  longer fails the run, but should still show up with `-v`/`--verbose` and in exports so
  it isn't silently swallowed.
- Path decoding should only apply to the local path portion, not to anchors/fragments —
  fragments already flow through unslugified reference-anchor validation, so double-check
  encoded fragments (e.g. `%23`, spaces) aren't double-decoded.
- Consider whether other percent-encoded reserved characters (`%20`, `%28`/`%29` for
  parentheses, non-ASCII via UTF-8 percent-encoding) all need to round-trip correctly, not
  just the space case — a fixture with a few of these would be worth adding to `fixtures/`.