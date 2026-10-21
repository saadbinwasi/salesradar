import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lama_scraper as ls  # noqa: E402
import maryum_maria_scraper as ms  # noqa: E402


def _v(opt1, opt2, available, price="3980.00", compare="9950.00"):
    return {"id": hash((opt1, opt2)) % 10**9, "title": f"{opt1} / {opt2}",
            "option1": opt1, "option2": opt2, "available": available,
            "price": price, "compare_at_price": compare}


def _lama_item(variants):
    return {"id": 5, "handle": "oxford-cardigan", "title": "OXFORD CARDIGAN",
            "product_type": "CARDIGANS", "options": [{"name": "Color"}, {"name": "Size"}],
            "variants": variants, "images": [{"src": "https://x/y.jpg"}]}


def test_lama_sizes_any_colour_counts(monkeypatch):
    monkeypatch.setattr(ls, "get_category", lambda *a, **k: "Sweaters")
    item = _lama_item([_v("BEIGE", "S", True), _v("BEIGE", "XXL", False),
                       _v("BLACK", "S", False), _v("BLACK", "XXL", False)])
    saved = ls.normalize_product(item, "Men")
    assert saved is not None
    assert saved["sizes"] == [{"size": "S", "available": True}, {"size": "XXL", "available": False}]


def test_lama_numeric_footwear_sizes(monkeypatch):
    monkeypatch.setattr(ls, "get_category", lambda *a, **k: "SLIDES")
    item = _lama_item([_v("BLACK", "36", True), _v("BLACK", "37", False)])
    saved = ls.normalize_product(item, "Women")
    assert saved["sizes"] == [{"size": "36", "available": True}, {"size": "37", "available": False}]


class _Resp:
    def __init__(self, data):
        self._d = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._d


class _Session:
    def __init__(self):
        self.headers = {}

    def get(self, *a, **k):
        item = {"id": 9, "handle": "olivedot", "title": "OLIVEDOT", "product_type": "Kaar",
                "options": [{"name": "Size"}],
                "variants": [
                    {"id": 1, "title": "S", "option1": "S", "available": True, "price": "3850.00", "compare_at_price": "5500.00"},
                    {"id": 2, "title": "M", "option1": "M", "available": False, "price": "3850.00", "compare_at_price": "5500.00"},
                ],
                "images": [{"src": "https://x/y.jpg"}]}
        return _Resp({"products": [item]})


def test_maryum_saves_sizes_without_touching_real_file(monkeypatch, tmp_path):
    out = tmp_path / "out.json"
    monkeypatch.setattr(ms, "OUTPUT_FILE", out)
    monkeypatch.setattr(ms.requests, "Session", _Session)
    ms.scrape_products()
    saved = json.loads(out.read_text())
    assert saved[0]["sizes"] == [{"size": "S", "available": True}, {"size": "M", "available": False}]
