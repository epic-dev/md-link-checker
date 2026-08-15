import requests

from md_link_checker.external import check_url, check_urls


def test_head_2xx_is_ok(requests_mock):
    requests_mock.head("https://ok.example.com", status_code=200)

    result = check_url("https://ok.example.com", timeout=5, retries=1)

    assert result.ok is True
    assert result.reason == ""
    assert result.unknown is False


def test_head_404_is_broken(requests_mock):
    requests_mock.head("https://missing.example.com", status_code=404)

    result = check_url("https://missing.example.com", timeout=5, retries=0)

    assert result.ok is False
    assert result.reason == "404"
    assert result.unknown is False


def test_head_403_is_unknown_not_broken(requests_mock):
    requests_mock.head("https://forbidden.example.com", status_code=403)

    result = check_url("https://forbidden.example.com", timeout=5, retries=0)

    assert result.ok is False
    assert result.unknown is True
    assert result.reason == "403"


def test_head_401_is_unknown(requests_mock):
    requests_mock.head("https://auth.example.com", status_code=401)

    result = check_url("https://auth.example.com", timeout=5, retries=0)

    assert result.ok is False
    assert result.unknown is True
    assert result.reason == "401"


def test_head_429_is_unknown(requests_mock):
    requests_mock.head("https://ratelimited.example.com", status_code=429)

    result = check_url("https://ratelimited.example.com", timeout=5, retries=0)

    assert result.ok is False
    assert result.unknown is True
    assert result.reason == "429"


def test_head_405_falls_back_to_get(requests_mock):
    requests_mock.head("https://headless.example.com", status_code=405)
    requests_mock.get("https://headless.example.com", status_code=200)

    result = check_url("https://headless.example.com", timeout=5, retries=0)

    assert result.ok is True


def test_connection_error_is_broken_with_reason(requests_mock):
    requests_mock.head("https://down.example.com", exc=requests.ConnectionError)
    requests_mock.get("https://down.example.com", exc=requests.ConnectionError)

    result = check_url("https://down.example.com", timeout=5, retries=0)

    assert result.ok is False
    assert result.reason == "connection error"


def test_timeout_is_broken_with_reason(requests_mock):
    requests_mock.head("https://slow.example.com", exc=requests.Timeout)
    requests_mock.get("https://slow.example.com", exc=requests.Timeout)

    result = check_url("https://slow.example.com", timeout=5, retries=0)

    assert result.ok is False
    assert result.reason == "timeout"


def test_retries_transient_error_then_succeeds(requests_mock):
    # The first attempt's HEAD fails, which triggers an immediate GET fallback
    # within that same attempt (also failing) before the retry loop tries again.
    requests_mock.head(
        "https://flaky.example.com",
        [{"exc": requests.ConnectionError}, {"status_code": 200}],
    )
    requests_mock.get("https://flaky.example.com", exc=requests.ConnectionError)

    result = check_url("https://flaky.example.com", timeout=5, retries=1)

    assert result.ok is True


def test_check_urls_deduplicates_and_returns_all(requests_mock):
    requests_mock.head("https://a.example.com", status_code=200)
    requests_mock.head("https://b.example.com", status_code=500)
    requests_mock.get("https://b.example.com", status_code=500)

    results = check_urls(
        ["https://a.example.com", "https://a.example.com", "https://b.example.com"],
        timeout=5, retries=0, concurrency=2,
    )

    assert set(results.keys()) == {"https://a.example.com", "https://b.example.com"}
    assert results["https://a.example.com"].ok is True
    assert results["https://b.example.com"].ok is False
