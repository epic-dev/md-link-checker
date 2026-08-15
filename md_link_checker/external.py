from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

import requests

_UNVERIFIABLE_STATUS_CODES = {401, 403, 429}


@dataclass
class ExternalCheckResult:
    ok: bool
    reason: str
    unknown: bool = False


def _get_fallback(url: str, timeout: int) -> tuple[requests.Response | None, str | None]:
    try:
        return requests.get(url, timeout=timeout, allow_redirects=True), None
    except requests.Timeout:
        return None, "timeout"
    except requests.ConnectionError:
        return None, "connection error"
    except requests.RequestException as e:
        return None, type(e).__name__


def _attempt(url: str, timeout: int) -> ExternalCheckResult:
    resp: requests.Response | None
    try:
        resp = requests.head(url, timeout=timeout, allow_redirects=True)
        needs_fallback = resp.status_code in (405, 501) or resp.status_code >= 500
    except requests.RequestException:
        resp = None
        needs_fallback = True

    if needs_fallback:
        resp, error_reason = _get_fallback(url, timeout)
        if resp is None:
            return ExternalCheckResult(ok=False, reason=error_reason or "unknown error")

    if 200 <= resp.status_code < 300:
        return ExternalCheckResult(ok=True, reason="")
    if resp.status_code in _UNVERIFIABLE_STATUS_CODES:
        return ExternalCheckResult(ok=False, reason=str(resp.status_code), unknown=True)
    return ExternalCheckResult(ok=False, reason=str(resp.status_code))


def check_url(url: str, timeout: int, retries: int) -> ExternalCheckResult:
    result = ExternalCheckResult(ok=False, reason="unknown error")
    for _ in range(retries + 1):
        result = _attempt(url, timeout)
        if result.ok or result.reason not in ("timeout", "connection error"):
            return result
    return result


def check_urls(
    urls: list[str],
    timeout: int,
    retries: int,
    concurrency: int,
    results: dict[str, ExternalCheckResult] | None = None,
) -> dict[str, ExternalCheckResult]:
    if results is None:
        results = {}
    pending = [u for u in dict.fromkeys(urls) if u not in results]
    if not pending:
        return results

    executor = ThreadPoolExecutor(max_workers=max(1, concurrency))
    future_to_url = {executor.submit(check_url, url, timeout, retries): url for url in pending}
    try:
        for future in as_completed(future_to_url):
            url = future_to_url[future]
            results[url] = future.result()
    except KeyboardInterrupt:
        executor.shutdown(wait=False, cancel_futures=True)
        raise
    else:
        executor.shutdown(wait=True)
    return results
