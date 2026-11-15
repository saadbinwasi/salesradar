"""Naye brands (Bonanza Satrangi, Breakout, Maria B., Edenrobe, Alkaram), perfume gender,
Unisex menu aur 'category samajh nahi aayi' alerts ke tests."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import category_rules as cr  # noqa: E402
import menu_tree  # noqa: E402
import shopify_sale_scraper as sss  # noqa: E402


def cfg(name):
    return sss.BRANDS[name]


def make(title, product_type="", tags=None, vendor="", body="", handle="x", sizes=("M",), compare=2000, price=1000):
    return {
        "id": abs(hash((title, product_type))) % 10**9,
        "title": title,
        "product_type": product_type,
        "tags": tags or [],
        "vendor": vendor,
        "body_html": body,
        "handle": handle,
        "variants": [
            {"available": True, "price": str(price), "compare_at_price": str(compare), "option1": s, "title": s}
            for s in sizes
        ],
        "images": [],
    }


def run(brand, **kw):
    item = sss.normalize_product(make(**kw), brand, cfg(brand), "sale")
    if item:
        item["original_category"] = item["category"]
        item["category"] = cr.display_category(item)
    return item


# ---------- brands registered ----------
def test_five_brands_registered():
    for name in ("Bonanza Satrangi", "Breakout", "Maria B.", "Edenrobe", "Alkaram"):
        assert name in sss.BRANDS
        assert sss.BRANDS[name]["collections"]
        assert sss.BRANDS[name]["output_file"].endswith("_products.json")


# ---------- drops ----------
def test_dropped_things_return_none():
    assert run("Breakout", title="WOOL BEANIE WITH INSIDE FUR", product_type="CAP") is None
    assert run("Breakout", title="TEXTURED SEMI-LONG GLOVES", product_type="GLOVES") is None
    assert run("Breakout", title="BEAR CHARM", product_type="CHARMS") is None
    assert run("Bonanza Satrangi", title="Lip Gloss", product_type="Beauty", tags=["beauty"]) is None


def test_cap_sleeve_top_is_not_dropped():
    item = run("Breakout", title="CAP SLEEVE TOP", product_type="WOVEN", tags=["women"])
    assert item is not None and item["category"] == "Shirts"


# ---------- Alkaram ----------
def test_alkaram_rts_is_unstitched_for_women():
    item = run(
        "Alkaram", title="RTS | SHIRT, TROUSER & DUPATTA", product_type="SHIRT, TROUSER & DUPATTA",
        tags=["ready to stitch", "women"],
    )
    assert item["original_category"] == "Unstitched"
    assert item["category"] == "Women's Unstitched"


def test_alkaram_abaya_and_stole_is_modest_wear_abaya():
    item = run("Alkaram", title="Pearl Abaya Set", product_type="ABAYA & STOLE", tags=["women"])
    assert item["category"] == "Modest Wear"
    assert cr.rtw_type_of(item) == "Abaya"


def test_alkaram_rtw_types_by_item_count():
    def rtw(title, tags):
        item = run("Alkaram", title=title, product_type="RTW", tags=tags)
        assert item["category"] == "Ready To Wear", item
        return cr.rtw_type_of(item)

    assert rtw("RTW | SHIRT, TROUSER & DUPATTA", ["women"]) == "3 Piece Suits"
    assert rtw("RTW | SHIRT & TROUSER", ["women"]) == "2 Piece Suits"
    assert rtw("RTW | KAMEEZ & SHALWAR", ["men"]) == "Suits"
    assert rtw("RTW | SHIRT, TROUSER, DUPATTA & SHAWL", ["women"]) == "4 Piece Suits"
    assert rtw("RTW | 1 PIECE EMBROIDERED SHIRT", ["women"]) == "Shirts & Tops"


def test_bonanza_one_piece_is_shirts_and_tops():
    item = run("Bonanza Satrangi", title="Black-Lawn-1 Piece (WP1PPBS26HR1F1)", product_type="RTW Basic",
               vendor="Summer '26 Women Pret")
    assert item["category"] == "Ready To Wear"
    assert cr.rtw_type_of(item) == "Shirts & Tops"
    assert item["gender"] == "Women"


def test_bonanza_vendor_gives_gender_when_tags_do_not():
    item = run("Bonanza Satrangi", title="Plain Shirt 1 Piece", product_type="RTW Basic", vendor="Summer '26 Men Pret")
    assert item["gender"] == "Men"


def test_un_stitched_spelling_is_unstitched():
    item = run("Bonanza Satrangi", title="Printed Lawn Un Stitched 3 Piece", vendor="Women")
    assert item["original_category"] == "Unstitched"


# ---------- Maria B. ----------
def test_maria_b_loose_fabrics_are_womens_unstitched():
    item = run("Maria B.", title="Embroidered Organza Fabric (2Pcs)", product_type="Loose Fabrics",
               tags=["dhldes:women unstitch embroidered shirt long scarf and trouser"])
    assert item["category"] == "Women's Unstitched"


def test_maria_b_luxury_formals_is_luxury_wear():
    item = run("Maria B.", title="Zarqa (BD-2901)", product_type="Luxury Formals",
               tags=["dhldes:women formal wear"])
    assert item["category"] == "Luxury Wear"


def test_maria_b_jewelry_is_accessories_and_bags_are_bags():
    jewel = run("Maria B.", title="Kashvi Earrings", product_type="Jewelry", tags=["dhldes:women earrings"])
    assert jewel["category"] == "Accessories"
    bag = run("Maria B.", title="Mini Tote Bag", product_type="Accessories", tags=["dhldes:women handbags"])
    assert bag["category"] == "Bags"


# ---------- Edenrobe ----------
def test_edenrobe_bags_and_earrings():
    assert run("Edenrobe", title="Crossbody Bag - EAWHB6-003", product_type="Woman Bags")["category"] == "Bags"
    assert run("Edenrobe", title="Link Earrings - EAWE6-001", product_type="Woman Earrings")["category"] == "Accessories"


def test_edenrobe_boys_polo_only_when_title_says_polo():
    polo = run("Edenrobe", title="Striped Polo - EBTPS6-010", product_type="Boys Polo Shirts", tags=["kids_sp"])
    assert polo["gender"] == "Kids" and polo["category"] == "POLO"
    check = run("Edenrobe", title="Check Shirt - EBTPS6-099", product_type="Boys Polo Shirts", tags=["kids_sp"])
    assert check["gender"] == "Kids" and check["category"] == "Shirts"


# ---------- Breakout ----------
def test_breakout_jumper_sweatshirt_polo_rules():
    jumper = run("Breakout", title="CROPPED OVERSIZED JUMPER", product_type="WOVEN", tags=["women"])
    assert jumper["category"] == "Sweaters"
    men_sweat = run("Breakout", title="BASIC SWEATSHIRT", product_type="UPPER", tags=["men"])
    assert men_sweat["category"] == "Sweatshirts"
    women_sweat = run("Breakout", title="BASIC CROPPED SWEATSHIRT", product_type="UPPER", tags=["women"])
    assert women_sweat["category"] == "Hoodies"
    men_polo = run("Breakout", title="RELAXED FIT TEXTURED POLO", product_type="POLO", tags=["men"])
    assert men_polo["category"] == "POLO"
    kids_polo = run("Breakout", title="BOYS COLLAR POLO", product_type="POLO", tags=["boys"])
    assert kids_polo["gender"] == "Kids" and kids_polo["category"] == "POLO"


# ---------- perfume gender ----------
def test_fragrance_gender_from_tags_then_description():
    assert sss.fragrance_gender({"tags": ["for him", "frgrances"]})[0] == "Men"
    assert sss.fragrance_gender({"tags": ["for her"]})[0] == "Women"
    assert sss.fragrance_gender({"tags": ["men", "unisex", "women"]})[0] == "Unisex"
    body = "<p>Notes: oud</p><p>Gender: Unisex</p><p>Category: Fragrance</p>"
    assert sss.fragrance_gender({"tags": [], "body_html": body}) == ("Unisex", "description")
    assert sss.fragrance_gender({"tags": [], "body_html": "<p>Gender For Him</p>"})[0] == "Men"
    assert sss.fragrance_gender({"tags": [], "body_html": "<p>Category: Fragrance</p>"}) == (None, "none")


def test_new_brand_fragrance_uses_description_and_unknown_becomes_unisex_with_alert(capsys):
    men = run("Bonanza Satrangi", title="ADVENTURE INFINITE - (100 ML)", product_type="Fragrance",
              body="<p>Gender: Men</p>")
    assert men["category"] == "Fragrances" and men["gender"] == "Men"

    sss._page_lookups["count"] = sss.MAX_PAGE_LOOKUPS  # product page par jaana band
    unknown = run("Bonanza Satrangi", title="Mystery Scent Gift Box", product_type="Fragrance", body="<p>deal</p>")
    assert unknown["gender"] == "Unisex"
    sss._flush_alerts("Bonanza Satrangi")
    assert "[ALERT] Bonanza Satrangi: perfume ka gender nahi mila" in capsys.readouterr().out
    sss._page_lookups["count"] = 0


# ---------- 'category samajh nahi aayi' ----------
def test_unclassified_product_makes_alert_but_dropped_ones_do_not(capsys):
    config = cfg("Edenrobe")
    weird = make("Mystery Thing 123", product_type="Stuff", handle="mystery-thing")
    assert sss.normalize_product(weird, "Edenrobe", config, "sale") is None
    sss._note_unclassified("Edenrobe", weird, config)
    cap = make("Wool Cap", product_type="Men Caps", handle="wool-cap")
    sss._note_unclassified("Edenrobe", cap, config)
    sss._flush_alerts("Edenrobe")
    out = capsys.readouterr().out
    assert "[ALERT] Edenrobe: category samajh nahi aayi" in out
    assert "mystery-thing" in out and "wool-cap" not in out


# ---------- Unisex menu ----------
def _tree(products):
    return menu_tree.build_menu_tree(
        products,
        lambda v: str(v or "").strip().lower(),
        lambda v: str(v or "").strip().lower(),
        cr.RULE_GROUPS,
        cr.rtw_type_of,
    )


def test_unisex_products_show_in_men_and_women_not_kids():
    products = [
        {"title": "A", "gender": "Unisex", "category": "Fragrances"},
        {"title": "B", "gender": "Men", "category": "Fragrances"},
        {"title": "C", "gender": "Women", "category": "Fragrances"},
        {"title": "D", "gender": "Kids", "category": "Fragrances"},
    ]
    tree = _tree(products)
    counts = {g["id"]: g["count"] for g in tree["genders"]}
    assert counts == {"men": 2, "women": 2, "kids": 1}
    assert tree["total"] == 4


def test_kids_menu_groups():
    kids = dict(menu_tree.MENU_GROUPS["kids"])
    assert kids["Shirts & Tops"] == ["Shirts", "T-Shirts", "Polo"]
    assert kids["Winter & Layers"] == ["Jackets", "Hoodies", "Sweaters", "Sweatshirts"]


# ---------- runner alert lines ----------
def test_marker_alerts_collects_alert_lines():
    import runner

    out = "hello\n[ALERT] Maria B.: category samajh nahi aayi: \"X\" -> https://u\nbye"
    assert runner.marker_alerts(out) == ['Maria B.: category samajh nahi aayi: "X" -> https://u']
