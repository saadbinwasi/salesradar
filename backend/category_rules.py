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



# --------------------------------------------------
# Ready To Wear (women) ke andar "type" filter: Suits, Shirts, Kurtas, ...
# --------------------------------------------------
import re as _re

RTW_TYPES = [
    "2 Piece Suits", "3 Piece Suits", "4 Piece Suits", "Suits", "Shirts & Tops", "Kurtas",
    "Co-ords & Sets", "Dresses & Frocks", "Kaftans", "Sarees", "Other",
]

_RTW_JUMPSUIT = _re.compile(r"jump\s*suit|jumpsuit")
_RTW_COORD = _re.compile(r"\bco[- ]?ords?\b|\bcoord|\bco[- ]?oed\b")
_RTW_THREE = _re.compile(r"\b(3|three)\s*[- ]?\s*(piece|pieces|pcs|pc)\b")
_RTW_FOUR = _re.compile(r"\b(4|four)\s*[- ]?\s*(piece|pieces|pcs|pc)\b")
_RTW_TWO = _re.compile(r"\b(2|two)\s*[- ]?\s*(piece|pieces|pcs|pc)\b")
_RTW_SUIT = _re.compile(r"\b(suit|suits|ensemble)\b")
_RTW_SET = _re.compile(r"\bsets?\b")
_RTW_KURTA = _re.compile(r"\b(kurta|kurtas|kurti|kurtis)\b")
_RTW_SHIRT = _re.compile(r"\b(shirt|shirts|top|tops|blouse|tee|tunic|kameez)\b")
_RTW_DRESS = _re.compile(r"\b(dress|dresses|frock|frocks|gown|maxi|kaftan|anarkali|pishwas|angrakha|jumpsuit)\b")
_RTW_SAREE = _re.compile(r"\b(saree|sari)\b")
_RTW_KAFTAN = _re.compile(r"\bkaftans?\b")


def rtw_type_of(product):
    """Ready To Wear product ka type (title se). Dusri category ho to None."""
    if str(product.get("category", "")).strip().lower() != READY_TO_WEAR.lower():
        return None

    title = str(product.get("title") or "").lower()
    brand = str(product.get("brand") or "").strip().lower()

    # ETHNC ke titles mein piece nahi likha hota: unka har "suit" 2 Piece mana gaya hai.
    if brand == "ethnc" and _re.search(r"\bsuits?\b", title) and not _RTW_JUMPSUIT.search(title):
        return "2 Piece Suits"
    if _RTW_JUMPSUIT.search(title):
        return "Dresses & Frocks"
    if _RTW_COORD.search(title):
        return "Co-ords & Sets"
    if _RTW_FOUR.search(title + " " + str(product.get("product_type") or "").lower().replace("-", " ")):
        return "4 Piece Suits"
    if _RTW_THREE.search(title):
        return "3 Piece Suits"
    if _RTW_TWO.search(title):
        return "2 Piece Suits"
    if _RTW_SUIT.search(title):
        return "Suits"
    if _RTW_SET.search(title):
        return "Co-ords & Sets"
    if _RTW_KURTA.search(title):
        return "Kurtas"
    if _RTW_SHIRT.search(title):
        return "Shirts & Tops"
    if _RTW_KAFTAN.search(title):
        return "Kaftans"
    if _RTW_DRESS.search(title):
        return "Dresses & Frocks"
    if _RTW_SAREE.search(title):
        return "Sarees"
    return "Other"



# --------------------------------------------------
# "Other" ki safai: scraper category khali ho (jaise Khaadi) to title se sahi category.
# Pants/Trousers/Shalwar/... -> apni category; Tunic/Blouse -> Ready To Wear;
# baqi (jo match na kare) Other mein hi rehta hai.
# --------------------------------------------------
_display_category_before_other_fix = display_category

_OTHER_TO_RTW = _re.compile(
    r"\b(tunic|tunics|blouse|blouses|shirt|shirts|top|tops|kurta|kurtas|kurti|kurtis|"
    r"kameez|dress|dresses|frock|frocks|kaftan|jumpsuit)\b"
)


def display_category(product):
    result = _display_category_before_other_fix(product)

    if str(result).strip().lower() != "other":
        return result

    probe = {**product, "category": READY_TO_WEAR}
    single = _split_ready_to_wear(probe)

    if single != READY_TO_WEAR:
        return single

    if _OTHER_TO_RTW.search(str(product.get("title") or "").lower()):
        return READY_TO_WEAR

    return result



# Trousers bhi exact-match category hai (warna filter mein title mein "trouser" wale sab aa jate)
def _ensure_trousers_group():
    global RULE_GROUPS
    if any(str(n).lower() == "trousers" for n in RULE_GROUPS):
        return
    if isinstance(RULE_GROUPS, list):
        RULE_GROUPS.append("Trousers")
    elif isinstance(RULE_GROUPS, (set, frozenset)):
        RULE_GROUPS = set(RULE_GROUPS) | {"Trousers"}
    elif isinstance(RULE_GROUPS, tuple):
        RULE_GROUPS = RULE_GROUPS + ("Trousers",)
    elif isinstance(RULE_GROUPS, dict):
        RULE_GROUPS["Trousers"] = {"trouser", "trousers"}


_ensure_trousers_group()



# "Other" bhi exact-match category hai: warna filter product_type "Other" wale sab (jo ab Pants wagaira hain) bhi dikha deta
def _ensure_other_group():
    global RULE_GROUPS
    if any(str(n).lower() == "other" for n in RULE_GROUPS):
        return
    if isinstance(RULE_GROUPS, list):
        RULE_GROUPS.append("Other")
    elif isinstance(RULE_GROUPS, (set, frozenset)):
        RULE_GROUPS = set(RULE_GROUPS) | {"Other"}
    elif isinstance(RULE_GROUPS, tuple):
        RULE_GROUPS = RULE_GROUPS + ("Other",)
    elif isinstance(RULE_GROUPS, dict):
        RULE_GROUPS["Other"] = {"other"}


_ensure_other_group()



# "Bottoms" wale titles (jo Other mein reh gaye) -> Trousers
_display_category_before_bottoms_fix = display_category
_BOTTOMS_RE = _re.compile(r"\bbottoms?\b")


def display_category(product):
    result = _display_category_before_bottoms_fix(product)
    if str(result).strip().lower() == "other" and _BOTTOMS_RE.search(str(product.get("title") or "").lower()):
        return "Trousers"
    return result


# "Modest Wear" (scarf, hijab) bhi exact-match category hai.
def _ensure_modest_group():
    global RULE_GROUPS
    if any(str(n).lower() == "modest wear" for n in RULE_GROUPS):
        return
    if isinstance(RULE_GROUPS, list):
        RULE_GROUPS.append("Modest Wear")
    elif isinstance(RULE_GROUPS, (set, frozenset)):
        RULE_GROUPS = set(RULE_GROUPS) | {"Modest Wear"}
    elif isinstance(RULE_GROUPS, tuple):
        RULE_GROUPS = RULE_GROUPS + ("Modest Wear",)
    elif isinstance(RULE_GROUPS, dict):
        RULE_GROUPS["Modest Wear"] = {"modest wear"}


_ensure_modest_group()


# --------------------------------------------------
# Men: Shirts / T-Shirts / POLO / Hoodies / Sweatshirts alag alag
# --------------------------------------------------
_display_category_before_apparel_fix = display_category

_APPAREL_SOURCES = {"shirts", "t-shirts", "hoodies", "polo", "polos", "sweatshirts"}
_APPAREL_HOODIE = _re.compile(r"\bhood(?:ie|ies)\b")
_APPAREL_SWEAT = _re.compile(r"\bsweat[\s-]?shirts?\b")
_APPAREL_POLO = _re.compile(r"\bpolos?\b")
_APPAREL_TEE = _re.compile(r"\bt[\s-]?shirts?\b|\btshirts?\b|\btees?\b")
_APPAREL_SHIRT = _re.compile(r"\bshirts?\b")


def display_category(product):
    result = _display_category_before_apparel_fix(product)

    if str(result).strip().lower() not in _APPAREL_SOURCES:
        return result
    if _clean(product.get("gender")) not in _MEN_GENDERS:
        return result

    text = " ".join(
        str(product.get(key) or "") for key in ("product_type", "title")
    ).lower()

    if _APPAREL_HOODIE.search(text):
        return "Hoodies"
    if _APPAREL_SWEAT.search(text):
        return "Sweatshirts"
    if _APPAREL_POLO.search(text):
        return "POLO"
    if _APPAREL_TEE.search(text):
        return "T-Shirts"
    if _APPAREL_SHIRT.search(text):
        return "Shirts"

    return result


def _ensure_exact_group(name):
    global RULE_GROUPS
    if any(str(n).lower() == name.lower() for n in RULE_GROUPS):
        return
    if isinstance(RULE_GROUPS, list):
        RULE_GROUPS.append(name)
    elif isinstance(RULE_GROUPS, (set, frozenset)):
        RULE_GROUPS = set(RULE_GROUPS) | {name}
    elif isinstance(RULE_GROUPS, tuple):
        RULE_GROUPS = RULE_GROUPS + (name,)
    elif isinstance(RULE_GROUPS, dict):
        RULE_GROUPS[name] = {name.lower()}


for _apparel_group in ("Shirts", "T-Shirts", "POLO", "Sweatshirts"):
    _ensure_exact_group(_apparel_group)

# ==========================================================
# BAGS / ACCESSORIES: purane bag naam ek "Bags" category mein.
# Asli naam original_category mein rehta hai; menu mein "+" ke children bante hain.
# ==========================================================
_BAG_DISPLAY_NAMES = {_clean(n) for n in (
    "Bags", "Handbags", "Crossbody Bags", "Shoulder Bags", "Handle Bags",
    "Party Bags", "Clutches", "Clutch", "Totes", "Tote Bags")}
_ACCESSORY_DISPLAY_NAMES = {"belts", "belt"}

for _group_name in ("Bags", "Accessories", "Fragrances", "Innerwear"):
    _ensure_exact_group(_group_name)

_display_category_before_bags = display_category


def display_category(product):
    result = _display_category_before_bags(product)
    key = _clean(result)
    if key in _BAG_DISPLAY_NAMES:
        return "Bags"
    if key in _ACCESSORY_DISPLAY_NAMES:
        return "Accessories"
    return result


_BAG_TYPES = (
    ("crossbody", "Crossbody Bags"),
    ("clutch", "Clutches"),
    ("tote", "Totes"),
    ("party", "Party Bags"),
    ("shoulder", "Shoulder Bags"),
    ("handle", "Handle Bags"),
    ("handbag", "Handle Bags"),
)


def _bag_type_from(text):
    for needle, label in _BAG_TYPES:
        if needle in text:
            return label
    return None


def bag_type_of(product):
    """Bags ki type (menu ke + ke children). Pehle asli category, phir title."""
    for source in (product.get("original_category"), product.get("title"), product.get("product_type")):
        found = _bag_type_from(_clean(source))
        if found:
            return found
    return "Other Bags"


_rtw_type_of_before_bags = rtw_type_of


def modest_type_of(product):
    text = f"{product.get('title') or ''} {product.get('product_type') or ''}".lower()
    if _re.search(r"\bhijabs?\b", text):
        return "Hijab"
    if _re.search(r"\b(abaya|abayas|burqa|jilbab)\b", text):
        return "Abaya"
    return "Other"


def rtw_type_of(product):
    category = _clean(product.get("category"))
    if category == "bags":
        return bag_type_of(product)
    if category == "modest wear":
        return modest_type_of(product)
    return _rtw_type_of_before_bags(product)


# ==========================================================
# NAYE BRANDS: Kids polo + Ready To Wear ke types (Alkaram, Bonanza, ...)
# ==========================================================
_NEW_BRAND_KEYS = {"bonanza satrangi", "breakout", "maria b.", "edenrobe", "alkaram"}
_KIDS_GENDERS = {"kids", "kid", "boys", "girls"}

_display_category_before_kids_polo = display_category


def display_category(product):
    """Kids ki 'Shirts' mein se jin ke TITLE mein polo ho, wo POLO. (Type ka naam nahi dekhte:
    Edenrobe ke 'Boys Polo Shirts' type mein 'Check Shirt' bhi hota hai.)"""
    result = _display_category_before_kids_polo(product)
    if (
        _clean(result) == "shirts"
        and _clean(product.get("gender")) in _KIDS_GENDERS
        and _APPAREL_POLO.search(str(product.get("title") or "").lower())
    ):
        return "POLO"
    return result


_NB_GARMENTS = {
    "shirt", "kameez", "qameez", "kurta", "kurti", "trouser", "trousers", "shalwar",
    "salwar", "dupatta", "pajama", "pyjama", "pants", "capri", "tights", "stole",
    "shawl", "jacket", "waistcoat", "coat", "top", "tunic",
}
_NB_ONE_PIECE = _re.compile(r"\b(1|one)\s*[- ]?\s*(piece|pc|pcs)\b")


def _nb_garments_in_title(title):
    """'RTW | SHIRT, TROUSER & DUPATTA' -> (3, {shirt, trouser, dupatta}); samajh na aaye to (0, set())."""
    text = _clean(title)
    text = _re.sub(r"^(rtw|rts|ready to wear)\s*\|\s*", "", text)
    text = text.split("|")[0]
    parts = [part.strip() for part in _re.split(r",|&|\band\b|\+", text) if part.strip()]
    words = set()
    for part in parts:
        found = set(_re.findall(r"[a-z]+", part))
        if not found or not found <= _NB_GARMENTS:
            return 0, set()
        words |= found
    return len(parts), words


def _nb_rtw_type(product):
    title = _clean(product.get("title"))
    if _NB_ONE_PIECE.search(title):
        return "Shirts & Tops"
    count, words = _nb_garments_in_title(title)
    if count == 2 and words & {"shalwar", "salwar"}:
        return "Suits"
    if count == 2:
        return "2 Piece Suits"
    if count == 3:
        return "3 Piece Suits"
    if count >= 4:
        return "4 Piece Suits"
    if count == 1:
        return "Kurtas" if words & {"kurta", "kurti"} else "Shirts & Tops"
    return None


_rtw_type_before_new_brands = rtw_type_of


def rtw_type_of(product):
    if (
        _clean(product.get("category")) == "ready to wear"
        and _clean(product.get("brand")) in _NEW_BRAND_KEYS
    ):
        found = _nb_rtw_type(product)
        if found:
            return found
    return _rtw_type_before_new_brands(product)


# ==========================================================
# 5 NAYE BRANDS (Sana Safinaz, Beechtree, Diners, Amir Adnan, The Hijab Company):
# scraper ne Ready To Wear ka jo "rtw_type" tay kiya, wahi type dikhao.
# ==========================================================
_rtw_type_before_ns_brands = rtw_type_of


def rtw_type_of(product):
    found = product.get("rtw_type")
    if found and _clean(product.get("category")) == "ready to wear":
        return found
    return _rtw_type_before_ns_brands(product)

