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
