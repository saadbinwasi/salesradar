try:
    from backend import product_images
except ImportError:
    import product_images


class FakeResponse:
    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


def test_404_js_marks_product_gone_and_drop_removes_it(monkeypatch):
    product_images._gone.clear()
    monkeypatch.setattr(product_images.requests, "get", lambda *a, **k: FakeResponse(404))
    assert product_images.fetch_text("https://x.com/products/dead.js") is None
    products = [
        {"product_url": "https://x.com/products/dead"},
        {"product_url": "https://x.com/products/alive?utm=1"},
    ]
    kept = product_images.drop_gone(products)
    product_images._gone.clear()
    assert [p["product_url"] for p in kept] == ["https://x.com/products/alive?utm=1"]


def test_other_errors_do_not_mark_gone(monkeypatch):
    product_images._gone.clear()
    monkeypatch.setattr(product_images.requests, "get", lambda *a, **k: FakeResponse(500))
    assert product_images.fetch_text("https://x.com/products/ok.js") is None
    assert product_images._gone == {}
    products = [{"product_url": "https://x.com/products/ok"}]
    assert product_images.drop_gone(products) == products


def test_fetch_text_retries_once_on_429(monkeypatch):
    calls = []

    def fake_get(*a, **k):
        calls.append(1)
        return FakeResponse(429) if len(calls) == 1 else FakeResponse(200, "ok")

    monkeypatch.setattr(product_images.requests, "get", fake_get)
    monkeypatch.setattr(product_images.time, "sleep", lambda s: None)
    assert product_images.fetch_text("https://x.com/products/a.js") == "ok"
    assert len(calls) == 2
