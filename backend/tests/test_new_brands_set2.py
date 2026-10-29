"""5 naye brands: Sana Safinaz, Beechtree, Diners, Amir Adnan, The Hijab Company.
Har product ka (category, gender, Ready To Wear type) unke apne data se."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import category_rules as cr  # noqa: E402
import menu_tree  # noqa: E402
import shopify_sale_scraper as sss  # noqa: E402


def make(title, ptype="", tags=(), vendor="", body=""):
    return {
        "id": abs(hash((title, ptype, vendor))) % 10**9,
        "title": title,
        "product_type": ptype,
        "tags": list(tags),
        "vendor": vendor,
        "body_html": body,
        "handle": "x",
        "variants": [
            {"available": True, "price": "1000", "compare_at_price": "2000", "option1": "M", "title": "M"}
        ],
        "images": [],
    }


def run(brand, **kw):
    return sss.normalize_product(make(**kw), brand, sss.BRANDS[brand], "sale")


CASES = [
    ("Sana Safinaz", dict(title="Stitched Printed Satin Shirt + Culotte"), ("Ready To Wear","Women","2 Piece Suits")),
    ("Sana Safinaz", dict(title="Stitched Printed Lawn Shirt+ Culotte"), ("Ready To Wear","Women","2 Piece Suits")),
    ("Sana Safinaz", dict(title="Stitched Embroidered Shirt + Culotte + Dupatta"), ("Ready To Wear","Women","3 Piece Suits")),
    ("Sana Safinaz", dict(title="Stitched Embroidered Lawn Shirt + Shalwar"), ("Ready To Wear","Women","Suits")),
    ("Sana Safinaz", dict(title="Stitched Printed Satin Shirt+  Shalwar"), ("Ready To Wear","Women","Suits")),
    ("Sana Safinaz", dict(title="Stitched Viscose Shirt"), ("Shirts","Women",None)),
    ("Sana Safinaz", dict(title="Lawn Embroidered Dupatta"), ("Dupatta","Women",None)),
    ("Sana Safinaz", dict(title="Stitched Lawn Shalwar"), ("Shalwar","Women",None)),
    ("Sana Safinaz", dict(title="Stitched Embroidered Linen Suit"), ("Ready To Wear","Women","Suits")),
    ("Sana Safinaz", dict(title="Stitched Blue Printed Dress"), ("Dresses","Women",None)),
    ("Sana Safinaz", dict(title="Stitched Satin Printed Set"), ("Ready To Wear","Women","Co-ords & Sets")),
    ("Sana Safinaz", dict(title="Stitched Luxury Pret Jacket & Bottom"), ("Ready To Wear","Women","2 Piece Suits")),
    ("Sana Safinaz", dict(title="Unstitched Printed 3 Piece Lawn Suit"), ("Unstitched","Women",None)),
    ("Sana Safinaz", dict(title="Stitched Kids Dyed Poplin Top", tags=["Kids"]), ("Shirts","Kids",None)),
    ("Sana Safinaz", dict(title="Stitched Kids Embroidered Lawn Suit"), ("Suits","Kids",None)),
    ("Sana Safinaz", dict(title="Stitched Kids Embroidered Lawn Set"), ("Suits","Kids",None)),
    ("Sana Safinaz", dict(title="Stitched Kids Printed Shirt + Bottom"), ("Suits","Kids",None)),
    ("Sana Safinaz", dict(title="Stitched Kids Bottom"), ("Trousers","Kids",None)),
    ("Sana Safinaz", dict(title="SS25WSU118-TR", tags=["Accessories","Bottoms","Sale"], body="Color: White Fabric: Polyester Dobby Cut: Culotte"), ("Culottes","Women",None)),
    ("Sana Safinaz", dict(title="RC24-D-10T", tags=["fabric=1356","luxury-pret","Resort-collection"], body="Description: x Color: Printed (Multi) Fabric: Poly Raw Silk Cut: Trouser"), ("Trousers","Women",None)),
    ("Sana Safinaz", dict(title="RC24-D-17S", tags=["fabric=1356","luxury-pret"], body="Description: Pack Light Color: Printed Fabric: Stripe Herringbone Cut: Short Shirt Slip: Not Included Dupatta: Not Included Trouser: Not Included"), ("Shirts","Women",None)),
    ("Sana Safinaz", dict(title="FW25SGE620P3", tags=["3-piece","RTW-signature"], body="Color: Beige Fabric: Khaddar Cut: Basic Slip: Not Included Dupatta: Beige Linen Dupatta Included Trouser: Beige Khaddar Culotte Included"), ("Ready To Wear","Women","3 Piece Suits")),
    ("Sana Safinaz", dict(title="FW25SGE618P3", tags=["rtw/signature"], body="Color: Green Ãƒ Cut: Boxy Ãƒ Ãƒ"), ("Ready To Wear","Women","3 Piece Suits")),
    ("Sana Safinaz", dict(title="SS24EXE137P3", tags=["ready to wear-exclusive"], body="Description: x Color: Green Fabric: Organza Cut: A-Line Dupatta: Included Trouser: Included"), ("Ready To Wear","Women","3 Piece Suits")),
    ("Sana Safinaz", dict(title="SS24FOR220P2T", tags=["formal","Luxury Pret","luxury pret-formals","pret-formals"], body="Description: x Cut: Short Shirt"), ("Luxury Wear","Women",None)),
    ("Sana Safinaz", dict(title="SS24SGE274", tags=["ready to wear-signature"], body="Description: Printed. Color: Multi Fabric: Indian Woven Net Cut: Basic Slip: Thai Silk Slip Included Dupatta: Not Included Trouser: Not Included"), ("Shirts","Women",None)),
    ("Sana Safinaz", dict(title="SS25MUZ101B-SH", tags=["Sale"], body="Color: Yellow Fabric: Lawn Cut: Basic Slip: Not Included Dupatta: Not Included But Can Be Paired With SS25MUZ101B-DUP Trouser: Not Included"), ("Shirts","Women",None)),
    ("Sana Safinaz", dict(title="N252-002-3CX", tags=["unstitched-fabric","unstitched fabric-nura festive'25 vol. ii"], body="Veiled"), ("Unstitched","Women",None)),
    ("Sana Safinaz", dict(title="SS24SH-FS-089", tags=["Accessories","accessories-shoes","accessories-shoes-womens"], body="Elevate your look"), ("Footwear","Women",None)),
    ("Sana Safinaz", dict(title="SS24GSH-FSD-011 (KIDS)", tags=["accessories-shoes-kids","Shoes"], body="Let those"), ("Footwear","Kids",None)),
    ("Sana Safinaz", dict(title="Silver Wavy Slide Sandals", tags=["accessories-shoes-womens"]), ("Slides","Women",None)),
    ("Sana Safinaz", dict(title="Blue Slingback Sandals", tags=["accessories-shoes-womens"]), ("Slingback","Women",None)),
    ("Sana Safinaz", dict(title="SS24STP171", tags=["Shoes","RTW-silk-tunics","ready-to-wear"], body="Description: An exquisite silhouette. Color: Multi Fabric: Crepe Cut: Aari Slip: Not Included Dupatta: Not Included Trouser: Not Included"), ("Shirts","Women",None)),
    ("Sana Safinaz", dict(title="SS25WSH176", tags=["ss-west","Sale"], body="Description: a dress patterned. Color: Multi Fabric: Cambric Cut: Dress"), ("Dresses","Women",None)),
    ("Sana Safinaz", dict(title="SS24GESD374", tags=["Kids","kids-essential"], body="Description: Give your little one a touch of chic Color: Multi Fabric: Lawn Cut: Shirt Slip: Not Included Dupatta: Not Included Trouser: Not Included"), ("Shirts","Kids",None)),
    ("Sana Safinaz", dict(title="SS24GWSK217", tags=["Kids","kids-western wear"], body="Color: Blue Fabric: Blended Jacquard Cut: Skirt"), ("Skirts","Kids",None)),
    ("Sana Safinaz", dict(title="SS24GBTD104", tags=["Kids","kids-bottoms"], body="Color: Green Fabric: Lawn Cut: Culotte"), ("Trousers","Kids",None)),
    ("Sana Safinaz", dict(title="Sc25gws390f", tags=["Kids"], body="Description: this dress redefines elegance with every wear. Color: White Fabric: Pique Fabric Cut:"), ("Dresses","Kids",None)),
    ("Sana Safinaz", dict(title="HM-ST-WP24-12", tags=["Home","Wrapping-Papers"]), None),
    ("Sana Safinaz", dict(title="Blue Stallion", tags=["Home","fabric=1356"]), None),
    ("Sana Safinaz", dict(title="Ayla Lounge Shirt", tags=["Home"]), ("Sleepwear","Women",None)),
    ("Beechtree", dict(title="BASIC STRAIGHT PANTS", ptype="PRET LOWERS"), ("Pants","Women",None)),
    ("Beechtree", dict(title="EMBROIDERED SLACK PANTS", ptype="PRET LOWERS"), ("Pants","Women",None)),
    ("Beechtree", dict(title="EMBROIDERED CULOTTE PANTS", ptype="PRET LOWERS"), ("Pants","Women",None)),
    ("Beechtree", dict(title="EMBROIDERED CULOTTE", ptype="PRET LOWERS"), ("Culottes","Women",None)),
    ("Beechtree", dict(title="EMBROIDERED SHALWAR", ptype="PRET LOWERS"), ("Shalwar","Women",None)),
    ("Beechtree", dict(title="EMBROIDERED CAMBRIC BOTTOM (PRET)", ptype="PRET LOWERS"), ("Trousers","Women",None)),
    ("Beechtree", dict(title="3 PIECE EMBROIDERED LAWN SUIT (HIGH CASUAL)", ptype="HIGH CASUAL"), ("Ready To Wear","Women","3 Piece Suits")),
    ("Beechtree", dict(title="2 PIECE EMBROIDERED JACQUARD SUIT (FLOW)", ptype="FLOW"), ("Ready To Wear","Women","2 Piece Suits")),
    ("Beechtree", dict(title="CO-ORD SET", ptype="FLOW"), ("Ready To Wear","Women","Co-ords & Sets")),
    ("Beechtree", dict(title="POLY CREPE DRESS (FLOW)", ptype="FLOW"), ("Dresses","Women",None)),
    ("Beechtree", dict(title="EMBROIDERED DORIA SHIRT (PRET)", ptype="PRET"), ("Shirts","Women",None)),
    ("Beechtree", dict(title="EMBROIDERED RAW SILK SHIRT (LUXURY PRET)", ptype="LUXURY PRET"), ("Shirts","Women",None)),
    ("Beechtree", dict(title="BASIC TEE", ptype="WESTERN"), ("T-Shirts","Women",None)),
    ("Beechtree", dict(title="V-NECK BATWING TOP", ptype="FLOW"), ("Tops","Women",None)),
    ("Beechtree", dict(title="3 PIECE PRINTED LAWN SUIT-SOLAR WHIMSY (UNSTITCHED)", ptype="BT-UNSTITCHED"), ("Unstitched","Women",None)),
    ("Beechtree", dict(title="FLORAL EMBROIDERED DRESS", ptype="BTK-WEST"), ("Dresses","Kids",None)),
    ("Beechtree", dict(title="2 PIECE FLORAL EMBROIDERED SUIT", ptype="BTK-EAST"), ("Suits","Kids",None)),
    ("Beechtree", dict(title="BASIC T-SHIRT", ptype="BTK-WEST"), ("T-Shirts","Kids",None)),
    ("Beechtree", dict(title="CAP SLEEVE TOP", ptype="WESTERN"), ("Tops","Women",None)),
    ("Diners", dict(title="Black Waistcoat", ptype="Waist Coat", vendor="D Man"), ("Waist Coat","Men",None)),
    ("Diners", dict(title="Light Purple Wash & Wear Shalwar Kameez", ptype="Shalwar Kameez", vendor="D Man"), ("Men's Stitched","Men",None)),
    ("Diners", dict(title="Coffee Brown Shalwar Kameez with Waistcoat", ptype="Shalwar Kameez Combo", vendor="D Man"), ("Men's Stitched","Men",None)),
    ("Diners", dict(title="White Cotton Fabric", ptype="Fabric", vendor="D Man"), ("Unstitched","Men",None)),
    ("Diners", dict(title="Charcoal Formal 2PC Suit", ptype="Suiting", vendor="D Man"), ("Blazers","Men",None)),
    ("Diners", dict(title="Blazer for Men's", ptype="Blazer", vendor="D Man"), ("Blazers","Men",None)),
    ("Diners", dict(title="Pink Tie With Pocket Square", ptype="Accessories", vendor="D Man"), None),
    ("Diners", dict(title="Brown Cap For Men", ptype="Accessories", vendor="D Man"), None),
    ("Diners", dict(title="Diner's Bow Tie SKU: QA09-Ferozi", ptype="Accessories", vendor="D Man"), None),
    ("Diners", dict(title="Black Men's Belt", ptype="Accessories", vendor="D Man"), ("Accessories","Men",None)),
    ("Diners", dict(title="Light Khaki Cotton Chino", ptype="Trouser", vendor="D Man"), ("Chinos","Men",None)),
    ("Diners", dict(title="Black Smart Fit Cotton Pants", ptype="Trouser", vendor="D Man"), ("Trousers","Men",None)),
    ("Diners", dict(title="Navy Blue Crew Neck T-Shirt", ptype="T-Shirt", vendor="D Man"), ("T-Shirts","Men",None)),
    ("Diners", dict(title="Classic Black Knitted Polo Shirt", ptype="T-Shirt", vendor="D Man"), ("Polo","Men",None)),
    ("Diners", dict(title="Burgundy Casual Knitted Trouser", ptype="CASUAL BOTTOM", vendor="D Man"), ("Trousers","Men",None)),
    ("Diners", dict(title="Men's Black Puffer Vest", ptype="Coats & Jackets", vendor="D Man"), ("Jackets","Men",None)),
    ("Diners", dict(title="Embroidered 2PC", ptype="2 Piece Stitched", vendor="Sohaye"), ("Ready To Wear","Women","2 Piece Suits")),
    ("Diners", dict(title="Green Printed Kurti With Dupatta", ptype="2 Piece Stitched", vendor="Sohaye"), ("Ready To Wear","Women","2 Piece Suits")),
    ("Diners", dict(title="Embroidered 3PC", ptype="3 Piece Stitched", vendor="Sohaye"), ("Ready To Wear","Women","3 Piece Suits")),
    ("Diners", dict(title="Printed Unstitched 3PC", ptype="Unstitched 3 Piece", vendor="Sohaye"), ("Unstitched","Women",None)),
    ("Diners", dict(title="Printed Dupatta", ptype="Stoles/Dupatta", vendor="Sohaye"), ("Dupatta","Women",None)),
    ("Diners", dict(title="Navy Blue Trouser", ptype="Woman Trouser", vendor="Sohaye"), ("Trousers","Women",None)),
    ("Diners", dict(title="Blue Shalwar", ptype="Woman Trouser", vendor="Sohaye"), ("Shalwar","Women",None)),
    ("Diners", dict(title="White Embroidered Kurti", ptype="1 Piece Stitched", vendor="Sohaye"), ("Ready To Wear","Women","Kurtas")),
    ("Diners", dict(title="Printed Shirt", ptype="1 Piece Stitched", vendor="Sohaye"), ("Shirts","Women",None)),
    ("Diners", dict(title="Printed Cream Kaftan", ptype="1 Piece Stitched", vendor="Sohaye"), ("Ready To Wear","Women","Kaftans")),
    ("Diners", dict(title="Knitted Co-ord Set", ptype="West", vendor="Sohaye"), ("Ready To Wear","Women","Co-ords & Sets")),
    ("Diners", dict(title="Woolen Mustard Plain Shawl", ptype="Women Shawl", vendor="Sohaye"), None),
    ("Diners", dict(title="Women's Sweater", ptype="Ladies Sweater", vendor="Sohaye"), None),
    ("Diners", dict(title="Cap Shawl", ptype="Ladies Sweater", vendor="Sohaye"), None),
    ("Diners", dict(title="Canvas Tote Bag", ptype="Accessories", vendor="Sohaye"), ("Bags","Women",None)),
    ("Diners", dict(title="Printed Teens 2Pc", ptype="Teens 2 Piece", vendor="Sohaye"), ("Suits","Kids",None)),
    ("Diners", dict(title="Sea Green Stylised Infant 2PC", ptype="Infant 2 Piece", vendor="Sohaye"), ("Suits","Kids",None)),
    ("Diners", dict(title="Mustard Dobby Girls Kurti", ptype="Girls Kurti", vendor="Sohaye"), ("Shirts","Kids",None)),
    ("Diners", dict(title="Dark Red Boys Kurta Pajama", ptype="Boys Shalwar Kameez", vendor="D-Juniors Boys"), ("Shalwar","Kids",None)),
    ("Diners", dict(title="Boys Royal Blue Waistcoat", ptype="Boys Shalwar Kameez", vendor="D-Juniors Boys"), ("Waist Coat","Kids",None)),
    ("Diners", dict(title="Light Blue Denim Jeans", ptype="Boys Trouser", vendor="D-Juniors Boys"), ("Jeans","Kids",None)),
    ("Diners", dict(title="Grey Boys Chino Pants", ptype="Boys Trouser", vendor="D-Juniors Boys"), ("Trousers","Kids",None)),
    ("Diners", dict(title="Batman Graphic Print Boys T-Shirt", ptype="Boys T-Shirts", vendor="D-Juniors Boys"), ("T-Shirts","Kids",None)),
    ("Diners", dict(title="Brown Suiting for Boys", ptype="Boys Suiting", vendor="D-Juniors Boys"), ("Suits","Kids",None)),
    ("Diners", dict(title="Pokemon Boys Hoodie With Trouser", ptype="Boys Combo", vendor="D-Juniors Boys"), ("Suits","Kids",None)),
    ("Diners", dict(title="Tight For Girl", ptype="Girls Trouser", vendor="D-Juniors Girls"), ("Trousers","Kids",None)),
    ("Diners", dict(title="Rust Shalwar For Girls", ptype="Girls Trouser", vendor="D-Juniors Girls"), ("Shalwar","Kids",None)),
    ("Diners", dict(title="Girls Frock", ptype="FROCKS", vendor="D-Juniors Girls"), ("Dresses","Kids",None)),
    ("Diners", dict(title="Girls Sweater SKU: KGE-0151-OFFWHITE", ptype="GIRLS SWEATERS", vendor="D-Juniors Girls"), ("Sweaters","Kids",None)),
    ("Diners", dict(title="Brown Casual Peshawari Sandal", ptype="Men Sandals", vendor="French Emporio"), ("Sandals","Men",None)),
    ("Diners", dict(title="Black Casual Shoes", ptype="Men Shoes", vendor="French Emporio"), ("Footwear","Men",None)),
    ("Diners", dict(title="Black Men Casual Sneaker", ptype="Men Sneakers", vendor="French Emporio"), ("Sneakers","Men",None)),
    ("Diners", dict(title="Ladies Formal Block Heels", ptype="WOMEN SHOES", vendor="French Emporio"), ("Footwear","Women",None)),
    ("Diners", dict(title="Maroon Crystal Bow Slides Slippers", ptype="WOMEN SHOES", vendor="French Emporio"), ("Slides","Women",None)),
    ("Amir Adnan", dict(title="PV Dark Olive Slim Fit Plain Kurta Pajama"), ("Men's Stitched","Men",None)),
    ("Amir Adnan", dict(title="PV Navy Blazer Slim Fit Plain Kameez Shalwar"), ("Men's Stitched","Men",None)),
    ("Amir Adnan", dict(title="Premium Satin Navy Blazer Embroidered Sherwani"), ("Men's Stitched","Men",None)),
    ("Amir Adnan", dict(title="Premium Karandi Jamawar Tap Shoe Embroidered Sherwani"), ("Men's Stitched","Men",None)),
    ("Amir Adnan", dict(title="Jamawar Green Traditional Waistcoat"), ("Waist Coat","Men",None)),
    ("Amir Adnan", dict(title="PV Tap Shoe Classic Fit Emb Kameez Shalwar"), ("Men's Stitched","Men",None)),
    ("Amir Adnan", dict(title="Poly Viscose Tap Shoe Shirt"), ("Shirts","Men",None)),
    ("Amir Adnan", dict(title="Signature Leather Tap Shoe Card Holder"), ("Accessories","Men",None)),
    ("Amir Adnan", dict(title="Metal Shoe Horn"), None),
    ("Amir Adnan", dict(title="Leather Care Wax"), None),
    ("Amir Adnan", dict(title="Black Leather Peshawari Sandal"), ("Sandals","Men",None)),
    ("Amir Adnan", dict(title="Basic Woolen Black Traditional Shawl"), ("Accessories","Men",None)),
    ("Amir Adnan", dict(title="Cotton Silk Cloud Dancer Slim Fit Pant Pajama"), ("Trousers","Men",None)),
    ("Amir Adnan", dict(title="Men's Premium Cotton Silk Wide Leg Straight Pants"), ("Trousers","Men",None)),
    ("Amir Adnan", dict(title="Swat - Fragrance For Him"), ("Fragrances","Men",None)),
    ("Amir Adnan", dict(title="Jersey Round Neck White T-Shirt"), ("T-Shirts","Men",None)),
    ("Amir Adnan", dict(title="Premium Jamawar Pink Jacket"), ("Jackets","Men",None)),
    ("Amir Adnan", dict(title="Premium Kambal Jamawar Winter Moss Traditional Jacket"), ("Jackets","Men",None)),
    ("Amir Adnan", dict(title="Classic Fit Band Collar Plain Kameez Shalwar", ptype="Menswear"), ("Men's Stitched","Men",None)),
    ("Amir Adnan", dict(title="Basic Poly Viscose Brown Slim Fit Kurta"), ("Men's Stitched","Men",None)),
    ("The Hijab Company", dict(title="Verona Shimmer Organza Hijab - Navy Blue"), ("Modest Wear","Women",None)),
    ("The Hijab Company", dict(title="Corsican Dream Abaya"), ("Modest Wear","Women",None)),
    ("The Hijab Company", dict(title="Satin Silk - Bundle of 6 - Flyer Packaging"), ("Modest Wear","Women",None)),
]


@pytest.mark.parametrize("brand,kw,want", CASES, ids=[f"{c[0]}:{c[1]['title'][:40]}" for c in CASES])
def test_category_gender_and_rtw_type(brand, kw, want):
    item = run(brand, **kw)
    if want is None:
        assert item is None
    else:
        assert (item["category"], item["gender"], item.get("rtw_type")) == want


def test_five_brands_registered():
    for name in ("Sana Safinaz", "Beechtree", "Diners", "Amir Adnan", "The Hijab Company"):
        assert name in sss.BRANDS
        assert sss.BRANDS[name]["collections"]
        assert sss.BRANDS[name]["output_file"].endswith("_products.json")


def test_ready_to_wear_type_comes_from_scraper():
    item = run("Beechtree", title="3 PIECE EMBROIDERED LAWN SUIT (HIGH CASUAL)", ptype="HIGH CASUAL")
    item["category"] = cr.display_category(item)
    assert item["category"] == "Ready To Wear"
    assert cr.rtw_type_of(item) == "3 Piece Suits"
    item = run("Sana Safinaz", title="SS24EXE137P3", body="Cut: A-Line Dupatta: Included Trouser: Included")
    item["category"] = cr.display_category(item)
    assert cr.rtw_type_of(item) == "3 Piece Suits"


def test_waist_coat_is_in_mens_traditional_menu():
    traditional = dict(menu_tree.MENU_GROUPS["men"])["Traditional"]
    assert "Waist Coat" in traditional and "Men's Stitched" in traditional


def test_unknown_product_sends_alert_with_url(capsys):
    raw = make("Mystery Thing", ptype="X")
    raw["handle"] = "mystery-thing"
    sss._note_unclassified("Sana Safinaz", raw, sss.BRANDS["Sana Safinaz"])
    sss._flush_alerts("Sana Safinaz")
    out = capsys.readouterr().out
    assert "[ALERT] Sana Safinaz: category samajh nahi aayi" in out
    assert "https://www.sanasafinaz.com/products/mystery-thing" in out


def test_dropped_product_sends_no_alert(capsys):
    raw = make("Pink Tie With Pocket Square", ptype="Accessories", vendor="D Man")
    sss._note_unclassified("Diners", raw, sss.BRANDS["Diners"])
    sss._flush_alerts("Diners")
    assert "[ALERT]" not in capsys.readouterr().out


def test_old_brands_are_not_touched():
    item = sss.normalize_product(
        make("Printed Lawn Shirt", ptype="Shirts"), "Alkaram", sss.BRANDS["Alkaram"], "sale"
    )
    assert item is None or item["brand"] == "Alkaram"

