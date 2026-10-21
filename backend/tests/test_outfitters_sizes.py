import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import outfitters_scraper as osc  # noqa: E402


def _variant(color, size, available, price="3490.00", compare="6980.00"):
    return {
        "id": hash((color, size)) % 10**9,
        "title": f"{color} / {size} / SS-26",
        "option1": color, "option2": size, "option3": "SS-26",
        "available": available, "price": price, "compare_at_price": compare,
    }


def _item(variants, title="Straight Fit Jeans"):
    return {
        "id": 1, "handle": "straight-fit-jeans", "title": title, "product_type": "Jeans",
        "options": [{"name": "Color"}, {"name": "Size"}, {"name": "Season"}],
        "variants": variants, "images": [{"src": "https://x/y.jpg"}],
    }


def test_size_is_available_when_any_colour_has_it():
    item = _item([
        _variant("Sand", "30", False), _variant("Black", "30", False),
        _variant("Sand", "32", False), _variant("Black", "32", True),
        _variant("Sand", "34", True),
    ])
    assert osc._feed_sizes(item) == [
        {"size": "30", "available": False},
        {"size": "32", "available": True},
        {"size": "34", "available": True},
    ]


def test_saved_product_carries_sizes():
    item = _item([_variant("Sand", "30", False), _variant("Sand", "32", True)])
    path = "/products/straight-fit-jeans"
    osc.PREFETCHED_PRODUCTS.clear()
    osc.PREFETCHED_PRODUCTS[path] = osc.feed_product_to_js_format(item)
    osc.PRODUCT_COLLECTION_BY_PATH[path] = osc.BASE_URL + "/collections/men-t-shirt-sale"
    product, status = osc.fetch_product(None, path)
    assert status == "saved"
    assert product["sizes"] == [{"size": "30", "available": False}, {"size": "32", "available": True}]


def test_no_size_option_gives_none():
    item = _item([_variant("Sand", "30", True)])
    item["options"] = [{"name": "Color"}]
    assert osc._feed_sizes(item) is None
