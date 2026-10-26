import json

import pytest

try:
    from backend import product_images as pi
except ImportError:
    import product_images as pi

KHAADI_PRODUCT = {
    "id": "k1",
    "product_url": "https://pk.khaadi.com/x/2-26-301-A-E1-VG_MULTI.html",
    "image_url": "https://pk.khaadi.com/dw/image/v2/BJTG_PRD/on/demandware.static/-/Sites-khaadi-master-catalog/default/dw1/images/hi-res/2-26-301-a-e1_multi_1.jpg?sw=400&sh=600",
}
KHAADI_HTML = (
    '<img src="https://pk.khaadi.com/dw/image/v2/BJTG_PRD/on/demandware.static/-/Sites-khaadi-master-catalog/default/dwA/images/hi-res/2-26-301-a-e1_multi_3.jpg?sw=100&amp;sh=150">'
    '<img src="https://pk.khaadi.com/dw/image/v2/BJTG_PRD/on/demandware.static/-/Sites-khaadi-master-catalog/default/dwB/images/hi-res/2-26-301-a-e1_multi_2.jpg?sw=100&amp;sh=150">'
    '<img src="https://pk.khaadi.com/dw/image/v2/BJTG_PRD/on/demandware.static/-/Sites-khaadi-master-catalog/default/dwC/images/hi-res/9-99-999-z_multi_1.jpg?sw=100">'
    '<img src="https://pk.khaadi.com/dw/image/v2/BJTG_PRD/on/demandware.static/-/Sites-khaadi-master-catalog/default/dwD/images/hi-res/2-26-301-a-e1_multi_1.jpg?sw=100">'
)
SHOPIFY_JS = json.dumps({"images": [
    "//cdn.shopify.com/s/files/a/1.jpg?v=1",
    "//cdn.shopify.com/s/files/a/2.jpg?v=1",
    "//cdn.shopify.com/s/files/a/1.jpg?v=2",
]})


@pytest.fixture(autouse=True)
def clear_cache():
    pi._cache.clear()
    yield
    pi._cache.clear()


def test_shopify_url_detection():
    assert pi.is_shopify_url("https://www.cocoon.pk/products/cosmos-lawn-suit?variant=1")
    assert not pi.is_shopify_url("https://pk.sapphireonline.pk/collections/x/products/ABC.html")
    assert not pi.is_shopify_url("https://pk.khaadi.com/x/y.html")
    assert pi.shopify_js_url("https://www.cocoon.pk/products/cosmos-lawn-suit?variant=1") == \
        "https://www.cocoon.pk/products/cosmos-lawn-suit.js"


def test_shopify_images_https_and_deduped_in_merge():
    images = pi.shopify_images(SHOPIFY_JS)
    assert all(u.startswith("https://cdn.shopify.com") for u in images)
    merged = pi._merge("https://cdn.shopify.com/s/files/a/1.jpg?v=1", images)
    assert [pi._key(u) for u in merged] == ["1.jpg", "2.jpg"]


def test_shopify_images_bad_input():
    assert pi.shopify_images(None) == []
    assert pi.shopify_images("not json") == []


def test_page_images_only_this_product_in_order_and_resized():
    images = pi.page_images(KHAADI_PRODUCT["product_url"], KHAADI_HTML, KHAADI_PRODUCT["image_url"])
    assert [pi._key(u) for u in images] == [
        "2-26-301-a-e1_multi_1.jpg",
        "2-26-301-a-e1_multi_2.jpg",
        "2-26-301-a-e1_multi_3.jpg",
    ]
    assert all("?" not in u for u in images)
    assert not any("9-99-999" in u for u in images)


def test_page_images_no_text_or_odd_image_name():
    assert pi.page_images("https://x.com/a.html", None, KHAADI_PRODUCT["image_url"]) == []
    assert pi.page_images("https://x.com/a.html", KHAADI_HTML, "https://x.com/photo.jpg") == []


def test_gallery_shopify_uses_js_and_caches():
    calls = []

    def fake(url):
        calls.append(url)
        return SHOPIFY_JS

    product = {"id": "s1", "product_url": "https://shop.example/products/a",
               "image_url": "https://cdn.shopify.com/s/files/a/1.jpg?v=1"}
    first = pi.get_gallery(product, fetch=fake)
    again = pi.get_gallery(product, fetch=fake)
    assert calls == ["https://shop.example/products/a.js"]
    assert first == again
    assert first["complete"] is True
    assert len(first["images"]) == 2


def test_gallery_falls_back_to_own_image_and_caches_failure():
    calls = []

    def broken(url):
        calls.append(url)
        return None

    product = {"id": "f1", "product_url": "https://shop.example/products/a",
               "image_url": "https://cdn.example/a_1.jpg"}
    result = pi.get_gallery(product, fetch=broken)
    pi.get_gallery(product, fetch=broken)
    assert result == {"images": ["https://cdn.example/a_1.jpg"], "complete": False}
    assert len(calls) == 1


def test_gallery_fetch_exception_is_safe():
    def boom(url):
        raise RuntimeError("down")

    product = {"id": "e1", "product_url": "https://shop.example/products/a", "image_url": "https://cdn.example/a_1.jpg"}
    assert pi.get_gallery(product, fetch=boom)["images"] == ["https://cdn.example/a_1.jpg"]


def test_endpoint(monkeypatch):
    from fastapi.testclient import TestClient

    try:
        from backend import main as m
    except ImportError:
        import main as m

    product = {"id": "zz-test-1", "product_url": "https://shop.example/products/a",
               "image_url": "https://cdn.example/a_1.jpg"}
    monkeypatch.setattr(m, "get_live_products", lambda *a, **k: [product])
    monkeypatch.setattr(pi, "fetch_text", lambda url, timeout=8: json.dumps({"images": ["//cdn.example/a_2.jpg"]}))
    client = TestClient(m.app)

    ok = client.get("/api/product-images/zz-test-1")
    assert ok.status_code == 200
    assert ok.json()["images"] == ["https://cdn.example/a_1.jpg", "https://cdn.example/a_2.jpg"]
    assert client.get("/api/product-images/nope").status_code == 404


def test_merge_strips_size_query_from_first_demandware_image():
    merged = pi._merge(KHAADI_PRODUCT["image_url"], [])
    assert "?" not in merged[0]
    assert merged[0].endswith("images/hi-res/2-26-301-a-e1_multi_1.jpg")


def test_page_images_stays_fast_on_huge_pages():
    import time

    junk = "a" * 400000
    html = (
        junk
        + ' <img src="https://pk.khaadi.com/dw/image/v2/X/images/hi-res/2-26-301-a-e1_multi_2.jpg?sw=100"> '
        + junk
    )
    started = time.time()
    images = pi.page_images(KHAADI_PRODUCT["product_url"], html, KHAADI_PRODUCT["image_url"])
    assert time.time() - started < 2
    assert len(images) == 1 and images[0].endswith("multi_2.jpg")
