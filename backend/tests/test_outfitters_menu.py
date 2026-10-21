import requests

from backend import outfitters_scraper as o

HTML = """
<div>
<details><summary class="x">Special Prices Flat 50% I 30% Off</summary>
<a href="https://outfitters.com.pk/collections/men-further-reduction-flat50-off">View All</a>
<a href="/collections/men-t-shirt-sale">T-Shirt</a>
<a href="/collections/men-shoes-sale">Footwear</a>
<a href="/collections/accessories-men-sale">Accessories</a>
<a href="https://outfitters.com.pk/collections/men-last-chance-60-off-beyond">60% off &amp; Beyond</a>
</details>
<details><summary>Special Prices Flat 50% I 30% Off</summary>
<a href="https://outfitters.com.pk/collections/women-further-reduction-flat50-off">View All</a>
<a href="/collections/dresses-jump-suits-sale">Dresses I Jumpsuits</a>
<a href="/collections/women-t-shirts-sale?x=1">T-Shirts</a>
<a href="/collections/women-underwears-sale">Briefs</a>
</details>
<details><summary>Special Prices Flat 50% I 30% Off</summary>
<a href="https://outfitters.com.pk/collections/toddler-girls-further-reduction-flat50-off">View All</a>
<a href="/collections/toddler-girl-t-shirts-sale">T-Shirts</a>
</details>
<details><summary>Other</summary><a href="/collections/men-polo-sale">View All</a></details>
</div>
"""

BASE = "https://outfitters.com.pk/collections/"


def test_menu_gives_clothing_links_for_men_and_women_including_extras():
    found = o.parse_menu_sale_collections(HTML)
    assert [i["url"] for i in found["Men"]] == [
        BASE + "men-further-reduction-flat50-off",
        BASE + "men-t-shirt-sale",
        BASE + "men-last-chance-60-off-beyond",
        BASE + "men-polo-sale",
    ]
    assert [i["url"] for i in found["Women"]] == [
        BASE + "women-further-reduction-flat50-off",
        BASE + "dresses-jump-suits-sale",
        BASE + "women-t-shirts-sale",
    ]
    assert [i["kind"] for i in found["Men"]] == ["view_all", "category", "last_chance", "extra"]


def test_no_menu_section_gives_empty():
    assert o.parse_menu_sale_collections("<html></html>") == {"Men": [], "Women": []}


def test_hardcoded_urls_are_gone():
    assert o.COLLECTION_URLS == []


class _Resp:
    def __init__(self, status, payload=None, headers=None, text=""):
        self.status_code = status
        self._payload = payload
        self.headers = headers or {}
        self.text = text

    def json(self):
        return self._payload

    def raise_for_status(self):
        pass

    def close(self):
        pass


class _Sess:
    def __init__(self, resp=None, exc=None):
        self.resp, self.exc = resp, exc

    def get(self, url, params=None, timeout=None):
        if self.exc:
            raise self.exc
        return self.resp


def test_empty_or_missing_collection_is_dropped():
    assert o._collection_has_products(_Sess(_Resp(200, {"products": []})), "u") is False
    assert o._collection_has_products(_Sess(_Resp(404)), "u") is False


def test_collection_with_products_or_unknown_is_kept():
    assert o._collection_has_products(_Sess(_Resp(200, {"products": [{"id": 1}]})), "u") is True
    assert o._collection_has_products(_Sess(_Resp(500)), "u") is True
    assert o._collection_has_products(_Sess(exc=requests.ConnectionError()), "u") is True


class _Site:
    """Chhoti si nakli site: homepage, redirects aur products.json."""

    def __init__(self, redirects, with_products):
        self.redirects = redirects
        self.with_products = set(with_products)

    def get(self, url, params=None, allow_redirects=True, stream=False, timeout=None):
        if url == o.BASE_URL:
            return _Resp(200, text=HTML)
        if url.endswith("/products.json"):
            coll = url[: -len("/products.json")]
            return _Resp(200, {"products": [{"id": 1}] if coll in self.with_products else []})
        if url in self.redirects:
            return _Resp(301, headers={"Location": self.redirects[url]})
        return _Resp(200)


def test_view_all_redirect_is_followed_and_categories_not_needed(monkeypatch):
    monkeypatch.setattr(o.time, "sleep", lambda s: None)
    site = _Site(
        redirects={
            BASE + "men-further-reduction-flat50-off": BASE + "men-special-prices-new-styles-added",
            BASE + "women-further-reduction-flat50-off": BASE + "women-special-prices-new-styles-added",
        },
        with_products={
            BASE + "men-special-prices-new-styles-added",
            BASE + "men-last-chance-60-off-beyond",
            BASE + "women-special-prices-new-styles-added",
            BASE + "men-t-shirt-sale",
        },
    )
    urls, found = o.discover_menu_sale_collections(site)
    assert urls == [
        BASE + "men-special-prices-new-styles-added",
        BASE + "men-last-chance-60-off-beyond",
        BASE + "women-special-prices-new-styles-added",
    ]
    assert found["Men"][0]["menu_url"] == BASE + "men-further-reduction-flat50-off"


def test_categories_are_used_when_view_all_is_empty(monkeypatch):
    monkeypatch.setattr(o.time, "sleep", lambda s: None)
    site = _Site(
        redirects={},
        with_products={
            BASE + "men-last-chance-60-off-beyond",
            BASE + "men-t-shirt-sale",
            BASE + "dresses-jump-suits-sale",
            BASE + "women-t-shirts-sale",
        },
    )
    urls, _found = o.discover_menu_sale_collections(site)
    assert urls == [
        BASE + "men-last-chance-60-off-beyond",
        BASE + "men-t-shirt-sale",
        BASE + "dresses-jump-suits-sale",
        BASE + "women-t-shirts-sale",
    ]
