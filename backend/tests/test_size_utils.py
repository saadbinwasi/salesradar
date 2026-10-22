import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from size_utils import canonical_sizes, derive_sizes, filter_sizes, is_size_token


def test_canonical_names():
    assert canonical_sizes("Small") == ["S"]
    assert canonical_sizes("X-Small") == ["XS"]
    assert canonical_sizes("Extra Small") == ["XS"]
    assert canonical_sizes("XS") == ["XS"]
    assert canonical_sizes("Extra Large") == ["XL"]
    assert canonical_sizes("X-Large") == ["XL"]
    assert canonical_sizes("xxl") == ["XXL"]
    assert canonical_sizes("S-M") == ["S", "M"]


def test_canonical_junk_and_other():
    assert canonical_sizes("Sold out") == []
    assert canonical_sizes("3PC") == []
    assert canonical_sizes("36") == ["Other"]
    assert canonical_sizes("FREE-SIZE") == ["Other"]
    assert canonical_sizes("6-7Y") == ["Other"]


def test_size_token_ignores_colours_and_seasons():
    for bad in ("Multi", "Navy", "Light Grey", "SS-26", "HS-25", "Unstitched", "Black"):
        assert is_size_token(bad) is False
    for good in ("M", "XL", "S-M", "36", "24", "Small"):
        assert is_size_token(good) is True


def test_derive_lama_style_skips_unavailable():
    lama = {"available_discounted_variants": [
        {"available": True, "selected_variant": "BLUE / 36"},
        {"available": True, "selected_variant": "BLUE / 38"},
        {"available": False, "selected_variant": "BLUE / 40"},
    ]}
    assert [s["size"] for s in derive_sizes(lama)] == ["36", "38"]


def test_derive_other_brand_styles():
    outfitters = {"available_discounted_variants": 1, "selected_variant": "White / S-M / SS-26"}
    assert [s["size"] for s in derive_sizes(outfitters)] == ["S-M"]
    furor_a = {"available_discounted_variants": 3, "selected_variant": "Navy / S"}
    furor_b = {"available_discounted_variants": 3, "selected_variant": "S / Multi"}
    assert [s["size"] for s in derive_sizes(furor_a)] == ["S"]
    assert [s["size"] for s in derive_sizes(furor_b)] == ["S"]
    maryum = {"available_discounted_variants": 3, "selected_variant": "L"}
    assert [s["size"] for s in derive_sizes(maryum)] == ["L"]
    assert derive_sizes({"selected_variant": "Unstitched"}) == []


def test_existing_sizes_are_kept():
    product = {"sizes": [{"size": "S", "available": True}], "selected_variant": "M"}
    assert derive_sizes(product) == product["sizes"]


def test_filter_sizes_only_available():
    product = {"sizes": [
        {"size": "Small", "available": True},
        {"size": "Medium", "available": False},
        {"size": "Extra Large", "available": True},
    ]}
    assert filter_sizes(product) == {"S", "XL"}
