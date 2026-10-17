
import json
from unittest.mock import Mock

import requests

import backend.discover_brands as discover_brands


def test_scan_brand_preserves_failed_status_on_request_error(monkeypatch):
    """A connection error should return check_failed."""
    def mock_get(*args, **kwargs):
        raise requests.ConnectionError("Website unavailable")

    monkeypatch.setattr(
        discover_brands.requests,
        "get",
        mock_get,
    )

    result = discover_brands.scan_brand({
        "brand_name": "Test Brand",
        "homepage": "https://example.com",
    })

    assert result["status"] == "check_failed"
    assert result["sale_links"] == []
    assert "Website unavailable" in result["error"]


def test_scan_brand_detects_sale_links(monkeypatch):
    """The scanner should detect sale links and ignore unrelated links."""
    response = Mock()

    # Required because scan_brand uses response.url for urljoin
    # and internal-link validation.
    response.url = "https://example.com"
    response.headers = {"Content-Type": "text/html"}
    response.text = """
    <html>
      <body>
        <a href="/sale">Summer Sale</a>
        <a href="/products/new">New Arrivals</a>
      </body>
    </html>
    """
    response.raise_for_status.return_value = None

    monkeypatch.setattr(
        discover_brands.requests,
        "get",
        lambda *args, **kwargs: response,
    )

    result = discover_brands.scan_brand({
        "brand_name": "Test Brand",
        "homepage": "https://example.com",
    })

    assert result["status"] == "sale_detected"
    assert len(result["sale_links"]) == 1
    assert result["sale_links"][0]["url"] == "https://example.com/sale"


def test_compare_results_detects_added_and_missing_links():
    """The comparison should identify newly added and missing sale links."""
    old_brand = {
        "brand_name": "Test Brand",
        "status": "sale_detected",
        "sale_links": [
            {
                "url": "https://example.com/old-sale",
                "link_text": "Old Sale",
            }
        ],
    }

    new_brand = {
        "brand_name": "Test Brand",
        "status": "sale_detected",
        "sale_links": [
            {
                "url": "https://example.com/new-sale",
                "link_text": "New Sale",
            }
        ],
    }

    events = discover_brands.compare_results(old_brand, new_brand)
    event_types = {event["event"] for event in events}

    assert "sale_link_added" in event_types
    assert "sale_link_missing" in event_types


def test_scan_all_brands_preserves_old_links_on_failure(
    monkeypatch,
    tmp_path,
):
    """A failed scan should preserve previously discovered sale links."""
    results_file = tmp_path / "discovered_sales.json"
    changes_file = tmp_path / "changes.json"

    old_link = {
        "url": "https://example.com/sale",
        "link_text": "Summer Sale",
        "likely_non_clothing": False,
    }

    old_data = {
        "generated_at": "2026-01-01T00:00:00+00:00",
        "total_brands": 1,
        "brands": [
            {
                "brand_name": "Test Brand",
                "homepage": "https://example.com",
                "status": "sale_detected",
                "sale_links": [old_link],
                "last_checked": "2026-01-01T00:00:00+00:00",
                "error": None,
            }
        ],
    }

    results_file.write_text(
        json.dumps(old_data),
        encoding="utf-8",
    )
    changes_file.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(
        discover_brands,
        "RESULTS_FILE",
        results_file,
    )
    monkeypatch.setattr(
        discover_brands,
        "CHANGES_FILE",
        changes_file,
    )
    monkeypatch.setattr(
        discover_brands,
        "BRANDS",
        [
            {
                "brand_name": "Test Brand",
                "homepage": "https://example.com",
            }
        ],
    )
    monkeypatch.setattr(
        discover_brands.time,
        "sleep",
        lambda _: None,
    )

    def fake_scan_brand(brand):
        return {
            "brand_name": brand["brand_name"],
            "homepage": brand["homepage"],
            "status": "check_failed",
            "sale_links": [],
            "last_checked": "2026-01-02T00:00:00+00:00",
            "error": "Website unavailable",
        }

    monkeypatch.setattr(
        discover_brands,
        "scan_brand",
        fake_scan_brand,
    )

    discover_brands.scan_all_brands()

    saved_data = json.loads(
        results_file.read_text(encoding="utf-8")
    )
    saved_brand = saved_data["brands"][0]

    assert saved_brand["status"] == "check_failed"
    assert saved_brand["sale_links"] == [old_link]
    assert saved_brand["error"] == "Website unavailable"

def test_scan_brand_retries_after_429(monkeypatch):
    """A 429 response should be retried before a successful scan."""
    rate_limited = Mock()
    rate_limited.status_code = 429
    rate_limited.headers = {"Retry-After": "0"}

    successful = Mock()
    successful.status_code = 200
    successful.url = "https://example.com"
    successful.headers = {"Content-Type": "text/html"}
    successful.text = '<a href="/sale">Summer Sale</a>'
    successful.raise_for_status.return_value = None

    responses = [rate_limited, successful]
    calls = []

    def mock_get(*args, **kwargs):
        calls.append(args[0])
        response = responses.pop(0)
        if response.status_code == 429:
            error = requests.HTTPError(
                "429 Too Many Requests",
                response=Mock(status_code=429, headers={"Retry-After": "0"}),
            )
            raise error
        return response

    monkeypatch.setattr(discover_brands.requests, "get", mock_get)
    monkeypatch.setattr(discover_brands.time, "sleep", lambda _: None)

    result = discover_brands.scan_brand({
        "brand_name": "Test Brand",
        "homepage": "https://example.com",
    })

    assert len(calls) == 2
    assert result["status"] == "sale_detected"
    assert result["sale_links"][0]["url"] == "https://example.com/sale"
