import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import discover_brands  # noqa: E402
import shopify_sale_scraper as sale  # noqa: E402
import shopify_scraper as whole  # noqa: E402


def test_junaid_jamshed_in_sale_scraper():
    cfgs = [c for c in sale.BRANDS.values() if c["output_file"] == "junaidjamshed_products.json"]
    assert len(cfgs) == 1
    assert cfgs[0]["base_url"] == "https://www.junaidjamshed.com"
    assert "sale-women" in cfgs[0]["collections"]


def test_image_and_cocoon_scan_whole_store():
    by_file = {c["output_file"]: c for c in whole.BRANDS.values()}
    assert by_file["image_products.json"]["base_url"] == "https://pk.image1993.com"
    assert by_file["cocoon_products.json"]["base_url"] == "https://www.cocoon.pk"
    assert by_file["image_products.json"]["collection"] is None
    assert by_file["cocoon_products.json"]["collection"] is None


def test_brand_names_match_discovery():
    text = str(discover_brands.BRANDS)
    for name in list(sale.BRANDS) + list(whole.BRANDS):
        if name in ("ETHNC", "Lulusar", "Gul Ahmed", "Generation", "Limelight"):
            continue
        assert name in text


def test_new_files_are_registered():
    names = ["junaidjamshed_products.json", "image_products.json", "cocoon_products.json"]
    for fname in ("runner.py", "main.py", "db_sync.py"):
        text = (BACKEND / fname).read_text(encoding="utf-8")
        for n in names:
            assert n in text, f"{fname} mein {n} nahi"


def test_category_fallbacks():
    gc = whole.get_category
    assert gc("Pant", "Bottoms") == "Pants"
    assert gc("Tango Culottes", "Bottoms") == "Culottes"
    assert gc("Embroidered Izaar", "Bottoms") == "Trousers"
    assert gc("Shants", "Bottoms") == "Trousers"
    assert gc("Izaar Pant", "Bottoms") == "Trousers"
    assert gc("Brown Crepe Co-ord Set", "") == "Suits"
    assert gc("Mint Margarita 2-Piece LAWN", "2-Piece") == "Suits"
    assert gc("Neelam", "4 Piece - Unstitched") == "Suits"
    assert gc("Mint Margarita Dupatta", "1-Piece") == "Dupatta"
    assert gc("Embroidered Dupatta", "Dupatta") == "Dupatta"
    assert gc("Summer Duppatta", "1-Piece") == "Dupatta"
    assert gc("Silk Scarf", "Scarves") == "Modest Wear"
    assert gc("E-Gift Card", "Gifting") == "Other"
    assert gc("Gift Box", "Gifting") == "Other"
    # pehle se chalne wale rules nahi badle
    assert gc("Black Linen Pleated Balloon Pants", "") == "Trousers"
    assert gc("Embroidered Top", "") == "Shirts"
    assert gc("Lawn Kurta", "") == "Suits"


def test_site_categories_for_new_brands():
    from backend import category_rules as cr
    assert "4 Piece Suits" in cr.RTW_TYPES
    assert "Modest Wear" in cr.RULE_GROUPS
    rtw = {"category": "Ready To Wear", "brand": "Image", "gender": "Women"}
    assert cr.rtw_type_of({**rtw, "title": "Neelam", "product_type": "4 Piece - Unstitched"}) == "4 Piece Suits"
    assert cr.rtw_type_of({**rtw, "title": "Embroidered 3 Piece Suit"}) == "3 Piece Suits"
    assert cr.rtw_type_of({**rtw, "title": "Mint Margarita 2-Piece LAWN"}) == "2 Piece Suits"
    assert cr.rtw_type_of({**rtw, "title": "Brown Crepe Co-ord Set"}) == "Co-ords & Sets"
    assert cr.display_category({"category": "Suits", "brand": "Wear Cocoon", "title": "Mint Margarita 2-Piece LAWN"}) == "Ready To Wear"
    assert cr.display_category({"category": "Dupatta", "brand": "Image", "title": "Embroidered Dupatta"}) == "Dupatta"
    assert cr.display_category({"category": "Modest Wear", "brand": "Image", "title": "Silk Scarf"}) == "Modest Wear"
