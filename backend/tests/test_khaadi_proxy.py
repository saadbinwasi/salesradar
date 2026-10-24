import khaadi_scraper

PROXY = "socks5h://127.0.0.1:9150"


def test_proxy_off_by_default(monkeypatch):
    monkeypatch.delenv("KHAADI_PROXY", raising=False)
    assert khaadi_scraper.proxy_config() is None
    assert khaadi_scraper.proxy_kwargs() == {}


def test_blank_proxy_is_off(monkeypatch):
    monkeypatch.setenv("KHAADI_PROXY", "   ")
    assert khaadi_scraper.proxy_config() is None


def test_proxy_on(monkeypatch):
    monkeypatch.setenv("KHAADI_PROXY", PROXY)
    assert khaadi_scraper.proxy_config() == {"http": PROXY, "https": PROXY}


def _run_breadcrumb(monkeypatch):
    seen = {}

    class Response:
        status_code = 404
        url = "https://pk.khaadi.com/x.html"
        text = ""

    def fake_get(url, **kwargs):
        seen.update(kwargs)
        return Response()

    monkeypatch.setattr(khaadi_scraper.requests, "get", fake_get)
    monkeypatch.setattr(khaadi_scraper.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(khaadi_scraper, "_page_checks_used", 0)
    khaadi_scraper.fetch_breadcrumb_verdict("https://pk.khaadi.com/x.html")
    return seen


def test_breadcrumb_request_uses_proxy(monkeypatch):
    monkeypatch.setenv("KHAADI_PROXY", PROXY)
    assert _run_breadcrumb(monkeypatch)["proxies"] == {"http": PROXY, "https": PROXY}


def test_breadcrumb_request_has_no_proxy_when_off(monkeypatch):
    monkeypatch.delenv("KHAADI_PROXY", raising=False)
    assert "proxies" not in _run_breadcrumb(monkeypatch)
