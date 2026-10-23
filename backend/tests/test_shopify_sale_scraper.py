import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import shopify_sale_scraper as s  # noqa: E402

CFG = {"base_url": "https://x.example", "collections": ["sale"]}


def prod(title, ptype="", price="100", compare="200", available=True, tags=""):
    return {
        "id": 1, "title": title, "product_type": ptype, "handle": "h", "tags": tags,
        "images": [{"src": "i.jpg"}],
        "variants": [{"available": available, "price": price,
                      "compare_at_price": compare, "title": "M"}],
    }


def test_real_discount_saved():
    item = s.normalize_product(prod("3 Piece Lawn Suit", "Women"), "B", CFG)
    assert item["category"] == "Ready To Wear"
    assert item["discount_percentage"] == 50.0
    assert item["product_url"] == "https://x.example/products/h"


def test_no_compare_price_or_sold_out_skipped():
    assert s.normalize_product(prod("Silk Dress", compare=None), "B", CFG) is None
    assert s.normalize_product(prod("Silk Dress", available=False), "B", CFG) is None
    assert s.normalize_product(prod("Silk Dress", price="300", compare="200"), "B", CFG) is None


def test_categories():
    c = s.classify
    assert c("3 Piece Unstitched Printed Lawn Suit", "Women Fabric") == "Unstitched"
    assert c("2 Piece Lawn Suit (Unstitched)", "Unstitched Printed") == "Unstitched"
    assert c("2 Piece Lawn Suit- Embroidered (Pret)", "RTW") == "Ready To Wear"
    assert c("Sea Shell Crinkle Co-Ord Set", "Color Crush") == "Ready To Wear"
    assert c("Midnight Muse Kurta", "The Art Of Patch") == "Ready To Wear"
    assert c("Silk Dress", "Western") == "Dresses"
    assert c("Relaxed Fit Tees", "Salt") == "T-Shirts"
    assert c("Zouk Embroidered Top", "Zouk") == "Shirts"
    assert c("Crushed Bottoms", "Batik Dori Tales") == "Trousers"
    assert c("Sandal", "Accessories") == "Footwear"
    assert c("Slide Heels", "Shoes") == "Footwear"


def test_non_clothing_skipped():
    c = s.classify
    assert c("Printed Bed Sheet Set", "Ideas Home") is None
    assert c("Flames Of Oud Perfume For Unisex", "Fragrances") == "Fragrances"
    assert c("Peach Shoulder Bag", "") == "Bags"
    assert c("Handle Clutch", "Bags") == "Bags"
    assert c("Crystal Necklace Set", "") == "Accessories"


def test_gender():
    g = s.detect_gender
    assert g("3 Piece Suit", "Women") == "Women"
    assert g("Regular Fit Embroidered Suits", "Men") == "Men"
    assert g("Lawn Suit", "Girls") == "Kids"
    assert g("Statement Top", "") == "Women"          # 'men' andar aane se Men nahi
    assert g("Top", "", "", "sale-men") == "Men"
    assert g("Top", "", "", "sale-women") == "Women"


def test_fetch_merges_and_skips_404(monkeypatch):
    class R:
        def __init__(self, code, data=None):
            self.status_code, self._d = code, data
        def raise_for_status(self):
            pass
        def json(self):
            return self._d

    def fake_get(url, params=None, timeout=0):
        if "missing" in url:
            return R(404)
        return R(200, {"products": [{"id": 1}, {"id": 2}]} if params["page"] == 1 else {"products": []})

    monkeypatch.setattr(s.session, "get", fake_get)
    monkeypatch.setattr(s.time, "sleep", lambda *_: None)
    cfg = {"base_url": "https://x.example", "collections": ["a", "missing", "b"]}
    out = s.fetch_brand_products("B", cfg)
    assert [p["id"] for p, _ in out] == [1, 2]


def test_fetch_failure_keeps_old_file(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "BASE_DIR", tmp_path)
    (tmp_path / "o.json").write_text("OLD")
    monkeypatch.setattr(s, "fetch_brand_products",
                        lambda *a: (_ for _ in ()).throw(RuntimeError("boom")))
    assert s.scrape_brand("B", {**CFG, "output_file": "o.json"}) is False
    assert (tmp_path / "o.json").read_text() == "OLD"


def test_real_data_fixes():
    c = s.classify
    assert c("DM-TL-002 Placemats Set", "Ideas Home") is None
    assert c("Olive 2 Pcs Embroidered Napkin Set", "") is None
    assert c("Anything", "Ideas Home") is None
    assert c("Modern Fit Dress Shirts", "Men") == "Shirts"
    assert c("Toddler Girl Black Non Denim Skirt", "") == "Skirts"
    assert c("Ice Blue Toddler Girl Denim Short", "") == "Shorts"
    assert c("Blue Denim Jeans", "") == "Jeans"
    assert c("Knit Tights (Pret)", "RTW") == "Trousers"
    assert c("Dyed Cotton Trouser", "Men") == "Trousers"
    assert c("Plain Cambric Shalwar", "RTW") == "Ready To Wear"
    assert c("3 Piece Lawn Suit- Embroidered (Pret)", "RTW") == "Ready To Wear"
    assert c("Cotton Kurta Trouser", "RTW") == "Ready To Wear"


def test_limelight_men_suit_is_unstitched_only_for_limelight():
    assert s.classify("Satin Suit", "Men", "", "Limelight") == "Unstitched"
    assert s.classify("Satin Suit", "Men", "", "Other") == "Ready To Wear"
