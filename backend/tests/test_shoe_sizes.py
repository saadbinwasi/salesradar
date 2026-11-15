import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import size_utils as su  # noqa: E402


def test_shoe_size_numbers():
    assert su.shoe_size("40") == "40"
    assert su.shoe_size(" 41 ") == "41"
    assert su.shoe_size("40.5") == "40.5"
    assert su.shoe_size("24") == "24"


def test_shoe_size_rejects_clothes_and_junk():
    for bad in ("XL", "M", "2-3Y", "12", "3", "100", "", None, "Sold out"):
        assert su.shoe_size(bad) is None


def test_filter_sizes_adds_shoe_size_and_keeps_other():
    product = {"sizes": [{"size": "40", "available": True}, {"size": "41", "available": False}]}
    assert su.filter_sizes(product) == {"40", "Other"}


def test_clothing_sizes_unchanged():
    product = {"sizes": [{"size": "M", "available": True}, {"size": "XL", "available": True}]}
    assert su.filter_sizes(product) == {"M", "XL"}


def test_shoe_size_accepts_eu_prefix():
    assert su.shoe_size("EU 40") == "40"
    assert su.shoe_size("eu41") == "41"
    assert su.shoe_size("EU 12") is None


def test_women_footwear_uk_sizes_become_eu():
    product = {
        "gender": "Women", "category": "Footwear",
        "sizes": [{"size": "5", "available": True}, {"size": "6", "available": False},
                  {"size": "11", "available": True}],
    }
    assert [x["size"] for x in su.derive_sizes(product)] == ["38", "39", "44"]
    assert {"38", "44"} <= su.filter_sizes(product)
    assert "39" not in su.filter_sizes(product)
    assert product["sizes"][0]["size"] == "5"  # asal data nahi badla


def test_uk_conversion_only_for_women_footwear_with_uk_sizes():
    eu = {"gender": "Women", "category": "Footwear", "sizes": [{"size": "38", "available": True}]}
    assert su.derive_sizes(eu)[0]["size"] == "38"
    kids = {"gender": "Kids", "category": "Footwear", "sizes": [{"size": "5", "available": True}]}
    assert su.derive_sizes(kids)[0]["size"] == "5"
    shirt = {"gender": "Women", "category": "Shirts", "sizes": [{"size": "5", "available": True}]}
    assert su.derive_sizes(shirt)[0]["size"] == "5"
