"""Manual category rules (Slack ke 'category samajh nahi aayi' alerts ke jawab) ke tests."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import shopify_sale_scraper as sss  # noqa: E402

mo = sss.manual_override


def test_rules_table():
    assert mo("Gul Ahmed", "Cambric Embroidered", "", "", "cambric-embroidered-co-ord-set-ipst-77207") == {
        "category": "Ready To Wear", "rtw_type": "Co-ords & Sets", "gender": "Women"}
    assert mo("Generation", "Embroidered Festive Potli")["category"] == "Bags"
    assert mo("Limelight", "Ring Strap Slides") == {"category": "Footwear", "gender": "Women"}
    assert mo("J.", "JTKS-A-39297/S25/JJ9269-PN") == {"category": "Unstitched", "gender": "Men"}
    assert mo("Sowears", "Sunlit Fleur CuffLinks")["category"] == "Accessories"
    assert mo("Bonanza Satrangi", "Two of a Kind Deal")["gender"] == "Unisex"
    assert mo("Breakout", "MULBERRY LACQUER COLLECTION (PACK OF 3)", "NAIL POLISH") == {
        "category": "Accessories", "gender": "Women", "force": True}
    assert mo("Breakout", "GIRLS METAL GLASSES", "GLASSES") == {"category": "Accessories", "gender": "Kids"}
    assert mo("Breakout", "GIRLS BASIC HIGHNECK", "KNIT")["category"] == "Sweaters"
    assert mo("Breakout", "BOYS MOCK NECK ZIPPER", "UPPER")["category"] == "Sweatshirts"
    assert mo("Breakout", "GIRLS FLORAL PRINTED PLAYSUIT", "KNIT")["category"] == "Dresses"
    assert mo("Breakout", "GIRLS LOBSTER GRAPHIC ZIPPER HOOD", "UPPER")["category"] == "Hoodies"
    assert mo("Edenrobe", "Drop Needle High Neck - EMTTF23-003", "Men High Necks") == {
        "category": "Sweaters", "gender": "Men"}
    assert mo("Alkaram", "Printed Casual Chiffon Dupatta", "STITCHED") == {"drop": True}


def test_other_brands_untouched():
    assert mo("Khaadi", "Embroidered Festive Potli") is None
    assert mo("Alkaram", "Lawn Suit", "STITCHED") is None


def test_classify_uses_rules_as_fallback():
    assert sss.classify("Embroidered Festive Potli", "", [], "Generation") == "Bags"
    assert sss.classify("Ring Strap Slides", "", [], "Limelight") == "Footwear"
    assert sss.classify("Printed Casual Chiffon Dupatta", "STITCHED", [], "Alkaram") is None


def test_nail_polish_not_dropped_even_with_beauty_tag():
    assert sss._is_intentional_drop("MULBERRY LACQUER COLLECTION", "NAIL POLISH", ["beauty"]) is False


def test_beechtree_scarf_goes_to_modest_wear():
    handler = sss._NS_HANDLERS["beechtree"]
    assert handler({}, "scarf", "SCARVES", [], "") == {"category": "Modest Wear", "gender": "Women"}


def _normalize(brand, title, ptype="", handle="x", tags=None):
    cfg = sss.BRANDS.get(brand)
    if cfg is None:
        pytest.skip(f"{brand} BRANDS mein nahi")
    try:
        from test_new_brands_patch import make
    except ImportError:
        pytest.skip("make() helper nahi mila")
    return sss.normalize_product(make(title, ptype, tags=tags or [], handle=handle), brand, cfg)


def test_normalize_end_to_end():
    item = _normalize("Generation", "Embroidered Festive Potli", handle="s26f7035")
    assert item and item["category"] == "Bags" and item["gender"] == "Women"
    item = _normalize("Gul Ahmed", "Cambric Embroidered", handle="cambric-embroidered-co-ord-set-ipst-77207")
    assert item and item["category"] == "Ready To Wear" and item.get("rtw_type") == "Co-ords & Sets"
    assert _normalize("Alkaram", "Printed Casual Chiffon Dupatta", "STITCHED") is None
