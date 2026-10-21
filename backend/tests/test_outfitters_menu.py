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


def test_menu_gives_clothing_links_for_men_and_women_only():
    found = o.parse_menu_sale_collections(HTML)
    assert [i["url"] for i in found["Men"]] == [
        BASE + "men-further-reduction-flat50-off",
        BASE + "men-t-shirt-sale",
        BASE + "men-last-chance-60-off-beyond",
    ]
    assert [i["url"] for i in found["Women"]] == [
        BASE + "women-further-reduction-flat50-off",
        BASE + "dresses-jump-suits-sale",
        BASE + "women-t-shirts-sale",
    ]


def test_no_menu_section_gives_empty():
    assert o.parse_menu_sale_collections("<html></html>") == {"Men": [], "Women": []}


def test_hardcoded_urls_are_gone():
    assert o.COLLECTION_URLS == []


class _Resp:
    def __init__(self, status, payload=None):
        self.status_code = status
        self._payload = payload

    def json(self):
        return self._payload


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
