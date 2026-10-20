import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import furor_scraper as fs  # noqa: E402


def _variant(opt1, opt2, available, price="990.00", compare="2690.00"):
    return {
        "id": hash((opt1, opt2)) % 10**9, "title": f"{opt1} / {opt2}",
        "option1": opt1, "option2": opt2, "available": available,
        "price": price, "compare_at_price": compare,
    }


def _item(options, variants):
    return {
        "id": 7, "handle": "graphic-tee", "title": "Graphic Tee", "product_type": "T-Shirts",
        "options": [{"name": n} for n in options], "variants": variants,
        "images": [{"src": "https://x/y.jpg"}],
    }


def _normalize(monkeypatch, item):
    monkeypatch.setattr(fs, "get_category", lambda *a, **k: "T-Shirts")
    return fs.normalize_product(item)


def test_size_first_option(monkeypatch):
    item = _item(["Size", "Color"], [
        _variant("S", "Purple", True), _variant("M", "Purple", True),
        _variant("L", "Purple", False), _variant("XL", "Purple", True),
    ])
    saved = _normalize(monkeypatch, item)
    assert saved is not None
    assert saved["sizes"] == [
        {"size": "S", "available": True}, {"size": "M", "available": True},
        {"size": "L", "available": False}, {"size": "XL", "available": True},
    ]


def test_size_second_option_any_colour(monkeypatch):
    item = _item(["Color", "Size"], [
        _variant("Black", "S", True), _variant("Black", "M", False),
        _variant("Brown", "S", False), _variant("Brown", "M", False),
    ])
    saved = _normalize(monkeypatch, item)
    assert saved["sizes"] == [{"size": "S", "available": True}, {"size": "M", "available": False}]


def test_no_size_option_gives_none(monkeypatch):
    item = _item(["Color"], [
        {"id": 1, "title": "Blue", "option1": "Blue", "available": True,
         "price": "990.00", "compare_at_price": "2690.00"},
    ])
    saved = _normalize(monkeypatch, item)
    assert saved is not None and saved["sizes"] is None
