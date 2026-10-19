"""Category rules: kuch categories ko saaf naam dena.

Asli data (database) kabhi nahi badalta; API jawab dene se pehle sirf dikhane wali
category badalti hai. Naya rule lagana ho to neeche list mein naam jodein.
"""

import re

WOMENS_UNSTITCHED = "Women's Unstitched"
MENS_UNSTITCHED = "Men's Unstitched"
LUXURY_WEAR = "Luxury Wear"
FOOTWEAR = "Footwear"
READY_TO_WEAR = "Ready To Wear"
RULE_GROUPS = (WOMENS_UNSTITCHED, MENS_UNSTITCHED, LUXURY_WEAR, FOOTWEAR, READY_TO_WEAR,
               "Dupatta", "Culottes", "Pants", "Shalwar", "Pajama", "Palazzo",
               "Capri", "Tights", "Leggings", "Gharara", "Sharara")


def _clean(value):
    text = str(value or "").replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", text).strip().lower()


# Maryum & Maria ki unstitched collections (category ke asli naam)
_MARYUM_MARIA_COLLECTIONS = [
    "Luxury Unstitched",
    "Luxury Unstitched 38",
    "Luxury Unstitched Edit-1",
    "Eid Edit Unstitched Lawn",
    "EID LUXURY LAWN-24'FORMAL WEAR-Lawn",
    "The Eid Affair",
    "Floral Chapter 1",
    "Bloom Poise Edit - 1",
    "Golden Hour",
    "Golden Hour Vol 2",
    "IZARA'25",
    "Shaahi Edit",
    "Celestine",
    "Amani",
    "Nayara",
    "Dali",
    "Koel",
    "SIA",
    "Kaar",
    "AKS Monochromatic",
]

_UNSTITCHED_CATEGORIES = {
    _clean(name)
    for name in ["Unstitched", "Men's Unstitched"] + _MARYUM_MARIA_COLLECTIONS
}

# Maryum & Maria ki formal / bridal collections -> "Luxury Wear"
_LUXURY_CATEGORIES = {
    _clean(name)
    for name in [
        "ADAAB'FORMAL WEAR-Fancy",
        "MEHR O MAAH'BRIDAL WEAR-Fancy",
        "Formal Edit 42",
        "Husn",
        "Serene",
        "Bridal Collection'BRIDAL WEAR-Fancy",
        "Khamaaj",
        "Rani Celeste",
        "RIWAYAT-FORMAL-WEAR",
        "ZAMANI BEGUM'FORMAL WEAR-Fancy",
        "Resplendent Collection'FORMAL WEAR-Fancy",
        "PARIZAY-24'FORMAL WEAR-Fancy",
        "gulshan-e-makhmal",
    ]
}

# Ye sab categories "Ready To Wear" mein dikhengi
_READY_TO_WEAR_CATEGORIES = {
    _clean(name)
    for name in [
        "Ready To Wear",
        "Suits",
        "Kurtas",
        "Pret Aurura'25",
        "DASTAAN PRET'24",
        "LAWN TROSUER'READY TO WEAR-Lawn",
        "Everywear 03",
        "Everywear 17",
        "Everywear Edit 04",
        "Everywear Edit 05",
        "Everywear 64",
        "Easy Glam",
        "Easy Glam 83",
        "Forever June Vol-1",
        "Forever June Vol-3",
        "Forever June Vol-4",
        "After June Vol 03",
        "MAH",
        "MIYA",
        "MIYA Edition 2",
        "Fynora",
        "Fynora Vl 2",
        "Fynora VI 2",
        "Serein",
        "CEIL-25",
    ]
}

_FOOTWEAR_CATEGORIES = {_clean(n) for n in ["Women's Shoes", "Moccasins", "Mules", "Block Heels", "Loafers"]}

_MEN_GENDERS = {"men", "man", "male", "mens", "men's"}


# Khaadi page crawl (Oct 2026): stitched products whose title/ID give no hint.
_KHAADI_STITCHED_IDS = {
    "5-26-103-F-D-VG_MULTI",  # Silk 3-Piece Suit
    "2-26-108-F-A-VG_MULTI",  # Floral 3-Piece Set
}


def _is_khaadi_tailored(product):
    title = _clean(product.get("title"))
    last = str(product.get("product_url") or "").split("?")[0].rstrip("/").rsplit("/", 1)[-1].upper()
    return (
        "tailored" in title
        or last.startswith("T-")
        or last.rsplit(".", 1)[0] in _KHAADI_STITCHED_IDS
    )


# Ready To Wear ke andar sirf ek cheez wale products ko alag category dena.
DUPATTA = "Dupatta"
CULOTTES = "Culottes"

# (category ka naam, title ke lafz) - jo pehle likha hai wo pehle jeetta hai.
_SINGLE_ITEMS = [
    (CULOTTES, {"culottes", "culotte", "cullotes", "cullote"}),
    ("Gharara", {"gharara", "ghararas"}),
    ("Sharara", {"sharara", "shararas"}),
    ("Palazzo", {"palazzo", "palazzos"}),
    ("Capri", {"capri", "capris"}),
    ("Tights", {"tight", "tights"}),
    ("Leggings", {"legging", "leggings"}),
    ("Pajama", {"pajama", "pajamas", "pyjama", "pyjamas"}),
    ("Shalwar", {"shalwar", "shalwars", "salwar"}),
    ("Pants", {"pant", "pants"}),
    ("Trousers", {"trouser", "trousers"}),
    (DUPATTA, {"dupatta", "dupattas", "chadar", "chaddar", "stole", "stoles"}),
]
# In lafzon ka matlab: poora suit/set ya upar ka libaas hai, alag nahi karna.
_MULTI_WORDS = {
    "piece", "pieces", "pcs", "pc", "suit", "suits", "set", "sets", "co", "ord",
    "coord", "coords", "shirt", "shirts", "kurta", "kurtas", "kurti", "kurtis",
    "tunic", "top", "tops", "frock", "dress", "kameez", "qameez", "angrakha",
    "gown", "jacket", "coat", "shrug", "cape", "waistcoat", "jumpsuit", "kaftan",
    "abaya", "maxi", "peplum", "blouse",
}


def _split_ready_to_wear(product):
    words = set(re.findall(r"[a-z]+", _clean(product.get("title"))))

    if words & _MULTI_WORDS:
        return READY_TO_WEAR

    found = [name for name, vocab in _SINGLE_ITEMS if words & vocab]

    if not found:
        return READY_TO_WEAR
    if DUPATTA in found and len(found) > 1:
        return READY_TO_WEAR  # dupatta + kuch aur = set

    return found[0]



def _base_display_category(product):
    """Product ki dikhane wali category (rule na lage to asli hi wapas)."""
    raw = product.get("category")
    category = _clean(raw)
    brand = _clean(product.get("brand"))

    if brand == "khaadi" and category in {"fabric", "fabrics", "other"} and _is_khaadi_tailored(product):
        return READY_TO_WEAR
    if category in _LUXURY_CATEGORIES:
        return LUXURY_WEAR

    if category in _FOOTWEAR_CATEGORIES:
        return FOOTWEAR
    if category in _READY_TO_WEAR_CATEGORIES:
        return READY_TO_WEAR

    is_unstitched = category in _UNSTITCHED_CATEGORIES or (
        brand == "khaadi" and category in {"fabric", "fabrics"}
    )

    if not is_unstitched:
        return raw

    if category == "men's unstitched" or _clean(product.get("gender")) in _MEN_GENDERS:
        return MENS_UNSTITCHED

    return WOMENS_UNSTITCHED


def apply_category_rules(products):
    """Products ki list; jin par rule lagta hai unki copy (asli naam original_category mein)."""
    output = []

    for product in products:
        new_category = display_category(product)

        if new_category != product.get("category"):
            product = {
                **product,
                "original_category": product.get("category"),
                "category": new_category,
            }

        output.append(product)

    return output

_base_display_category_fn = _base_display_category


def display_category(product):
    """Final category: base rules, phir Ready To Wear ke andar Dupatta/Pants/Shalwar/..."""
    result = _base_display_category_fn(product)
    if result == READY_TO_WEAR:
        return _split_ready_to_wear(product)
    return result
