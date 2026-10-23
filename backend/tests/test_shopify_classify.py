import sys
from pathlib import Path

import pytest

_here = Path(__file__).resolve().parent
for _cand in (_here.parent, _here.parent / "backend", _here.parent.parent / "backend"):
    if (_cand / "shopify_sale_scraper.py").exists():
        sys.path.insert(0, str(_cand))
        break

import shopify_sale_scraper as m  # noqa: E402

CASES = [
    ("Regular Fit Chino", "Salt", "", "Trousers"),
    ("Toddler Girl Purple Knit Legging", "Salt", "", "Trousers"),
    ("Slim Fit Ttouser", "Salt", "", "Trousers"),
    ("White Screen Printed Cambric Churidar", "Women", "", "Trousers"),
    ("Toddler Girls Plain Skrit", "Salt", "", "Skirts"),
    ("Crew Neck Swearshirt", "Salt", "", "Hoodies"),
    ("Sweat Crew Neck", "Salt", "", "Hoodies"),
    ("Regular Fit Hooded Zipper", "Salt", "", "Hoodies"),
    ("Regular Fit Knitted Zipper", "Women", "Hoodies PK-438179", "Hoodies"),
    ("Regular Fit Knitted Zipper", "Salt", "PK-439380", "Sweaters"),
    ("Shacket", "Salt", "", "Jackets"),
    ("Regular Fit Knitted Vest", "Salt", "", "Sweaters"),
    ("Regular Fit Vest", "Women", "Vest", "Jackets"),
    ("Mock neck Rib Tanktop", "Salt", "", "T-Shirts"),
    ("Sando", "Salt", "Active Wear", "T-Shirts"),
    ("Light Blue Knit", "Salt", "PK-T-Shirt 231-213-010 A Sale", "T-Shirts"),
    ("Opal Mist Unstitched Fabric Cotton", "Men", "", "Unstitched"),
    ("Chairman Latha Unstitched Fabric Cotton - Pouch Pack", "Men", "", "Unstitched"),
    ("Crinkle Velvet", "Women", "2 Piece PK-447741", "Ready To Wear"),
    ("Brown Shoulder Bag", "Accessories", "", "Bags"),
    ("Handbag", "Accessories", "", "Bags"),
    ("Peach Shoulder Bag", "", "", "Bags"),
    ("Gold Hair Clip", "Accessories", "", "Accessories"),
    ("Acrylic Dyed Shawl", "Women", "Shawls", "Accessories"),
    ("Pashmina Blended Shawl with Gift Box", "Men", "", "Accessories"),
    ("Mirage Perfume For Women", "Fragrances", "", "Fragrances"),
    ("Assorted Woven Boxers (Pack of 3)", "Salt", "Men Essential", "Innerwear"),
    ("Black", "Salt", "PK-412527 PK-MN-TRC-WS24-009B Sale Trousers Winter Edit Salt Men", "Trousers"),
    ("Printed Bed Sheet Set", "Ideas Home", "", None),
]


@pytest.mark.parametrize("title,ptype,tags,expected", CASES)
def test_classify_new_rules(title, ptype, tags, expected):
    assert m.classify(title, ptype, tags, "Gul Ahmed") == expected


@pytest.mark.parametrize("title,ptype", [
    ("Printed Lawn 3 Piece Suit", "Women"),
    ("Slim Fit Jeans", "Salt"),
    ("Cotton Kurta", "Women"),
    ("Basic Tee", "Salt"),
])
def test_old_results_unchanged(title, ptype):
    old = m._classify_core(title, ptype, "", "Gul Ahmed")
    assert old is not None
    assert m.classify(title, ptype, "", "Gul Ahmed") == old


def test_home_is_discarded_in_coverage():
    product = {"title": "Printed Bed Sheet Set", "product_type": "Ideas Home", "variants": []}
    status, category, _gender = m._coverage_status(product, "Gul Ahmed", "printed-bed-sheet-set")
    assert status == "discarded_home"
    assert category is None


def test_unknown_item_stays_no_category():
    product = {"title": "Xyzzy", "product_type": "Misc", "variants": []}
    status, category, _gender = m._coverage_status(product, "Gul Ahmed", "xyzzy")
    assert status == "no_category"
