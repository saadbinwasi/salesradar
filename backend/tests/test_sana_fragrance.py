"""Sana Safinaz fragrances / cushion / shorts, aur Beechtree kids dupatta."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import menu_tree  # noqa: E402,F401
import shopify_sale_scraper as sss  # noqa: E402


def make(title, handle, ptype="", tags=(), body=""):
    return {
        "id": abs(hash((title, handle))) % 10**9,
        "title": title,
        "product_type": ptype,
        "tags": list(tags),
        "vendor": "",
        "body_html": body,
        "handle": handle,
        "variants": [
            {"available": True, "price": "1000", "compare_at_price": "2000", "option1": "M", "title": "M"}
        ],
        "images": [],
    }


def run(brand, raw):
    return sss.normalize_product(raw, brand, sss.BRANDS[brand], "sale")


@pytest.mark.parametrize(
    "title,handle",
    [
        ("Cafe Rose", "cafe-rose"),
        ("Muse", "muse-pf26-mse-004"),
        ("Velvet Citrus", "velvet-citrus"),
        ("Pink Rush", "pink-rush"),
        ("Echo", "echo-pf26-eho-005"),
        ("Halo", "halo-pf26-hlo-003"),
        ("Aura", "aura-pf26-ara-006"),
        ("Wild Flower", "wild-flower"),
    ],
)
def test_sana_fragrances_are_women_fragrances(title, handle):
    item = run("Sana Safinaz", make(title, handle))
    assert item is not None
    assert (item["category"], item["gender"]) == ("Fragrances", "Women")


def test_sana_fragrance_by_description_words():
    item = run("Sana Safinaz", make("Midnight Bloom", "midnight-bloom", body="Eau de parfum. Top notes: rose."))
    assert (item["category"], item["gender"]) == ("Fragrances", "Women")


def test_sana_cushion_is_dropped():
    raw = make("Abstract Whimsy", "abstract-whimsy-hm25-tw-pct-12")
    assert run("Sana Safinaz", raw) is None


def test_sana_cushion_by_word_is_dropped():
    assert run("Sana Safinaz", make("Velvet Square", "velvet-square", body="A soft cushion cover")) is None


def test_sana_shorts_are_dropped_without_alert(capsys):
    raw = make("Stitched Resort Lawn Shorts", "stitched-resort-lawn-shorts")
    assert run("Sana Safinaz", raw) is None
    sss._note_unclassified("Sana Safinaz", raw, sss.BRANDS["Sana Safinaz"])
    sss._flush_alerts("Sana Safinaz")
    assert "[ALERT]" not in capsys.readouterr().out


def test_sana_clothes_still_work():
    item = run("Sana Safinaz", make("Stitched Viscose Shirt", "stitched-viscose-shirt"))
    assert (item["category"], item["gender"]) == ("Shirts", "Women")
    code = run("Sana Safinaz", make("SS25WSU118-TR", "ss25wsu118-tr", tags=["Bottoms"], body="Color: White Fabric: Dobby Cut: Culotte"))
    assert (code["category"], code["gender"]) == ("Culottes", "Women")


def test_beechtree_kids_dupatta():
    item = run("Beechtree", make("SHIMMER BORDER DUPATTA", "bk12601gewdupt03-pink", ptype="BTK-EAST"))
    assert (item["category"], item["gender"]) == ("Dupatta", "Kids")


def test_beechtree_women_dupatta_unchanged():
    item = run("Beechtree", make("Embroidered Dupatta", "x-dupatta", ptype="BT-EAST"))
    assert item is not None and item["gender"] == "Women"
