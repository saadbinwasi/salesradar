"""Size helpers: har brand sizes alag tareeqe se likhta hai, yahan sab ek jaisa banta hai."""
import re

_LETTER = {
    "xxs": "XXS", "xxsmall": "XXS", "extraextrasmall": "XXS",
    "xs": "XS", "xsmall": "XS", "extrasmall": "XS",
    "s": "S", "small": "S",
    "m": "M", "medium": "M",
    "l": "L", "large": "L",
    "xl": "XL", "xlarge": "XL", "extralarge": "XL",
    "xxl": "XXL", "2xl": "XXL", "xxlarge": "XXL", "extraextralarge": "XXL",
    "xxxl": "XXXL", "3xl": "XXXL",
}
_JUNK = re.compile(r"^(sold\s*out|\d+\s*pc|\d+\s*piece.*)$", re.I)
_RANGE = re.compile(r"^([a-z]{1,3})\s*[-/]\s*([a-z]{1,3})$", re.I)
_NUMERIC = re.compile(r"^\d{1,2}(\s*(-|to)\s*\d{1,2})?\s*(y|yrs?|years?)?$", re.I)


def _key(text):
    return re.sub(r"[\s_\-]+", "", str(text).lower())


def canonical_sizes(label):
    """Ek size label ko XS/S/M/L/XL/XXL (ya "Other") mein badlo. Kachra label -> []."""
    text = str(label or "").strip()
    if not text or _JUNK.match(text):
        return []
    key = _key(text)
    if key in _LETTER:
        return [_LETTER[key]]
    match = _RANGE.match(text)
    if match:
        first = _LETTER.get(_key(match.group(1)))
        second = _LETTER.get(_key(match.group(2)))
        if first and second:
            return [first] if first == second else [first, second]
    return ["Other"]


def is_size_token(token):
    """True sirf tab jab token asli size jaisa lage (rang ya season nahi)."""
    text = str(token or "").strip()
    if not text or _JUNK.match(text):
        return False
    if _key(text) in _LETTER:
        return True
    match = _RANGE.match(text)
    if match and _LETTER.get(_key(match.group(1))) and _LETTER.get(_key(match.group(2))):
        return True
    return bool(_NUMERIC.match(text))


def derive_sizes(product):
    """Product ke sizes [{"size", "available"}]. sizes na ho to variants se nikalo."""
    sizes = product.get("sizes")
    if isinstance(sizes, list) and sizes:
        return sizes

    variants = product.get("available_discounted_variants")
    sources = []
    if isinstance(variants, list):
        for variant in variants:
            if isinstance(variant, dict) and variant.get("available", True) is not False:
                sources.append(variant.get("selected_variant"))
    else:
        sources.append(product.get("selected_variant"))

    found, seen = [], set()
    for text in sources:
        for part in str(text or "").split("/"):
            part = part.strip()
            if is_size_token(part):
                if part.lower() not in seen:
                    seen.add(part.lower())
                    found.append({"size": part, "available": True})
                break
    return found


_SHOE = re.compile(r"^(?:eu\s*)?(\d{2})(\.5)?$", re.I)


def shoe_size(label):
    """Jootay ka size ("40", "40.5"): 24 se 50 ke darmiyan ka number, warna None."""
    match = _SHOE.match(str(label or "").strip())
    if match and 24 <= int(match.group(1)) <= 50:
        return match.group(1) + (match.group(2) or "")
    return None


def filter_sizes(product):
    """Product ke available sizes ka canonical set (size filter ke liye)."""
    result = set()
    for item in derive_sizes(product):
        if isinstance(item, dict) and item.get("available"):
            result.update(canonical_sizes(item.get("size")))
            shoe = shoe_size(item.get("size"))
            if shoe:
                result.add(shoe)
    return result


# ---------- UK -> EU (Women ke jootay) ----------
# Kuch brands (jaise J. ka khussa) UK sizes 5-11 dete hain. Site par sab EU mein dikhta hai.
UK_TO_EU = {str(n): str(n + 33) for n in range(3, 13)}  # 5 -> 38 ... 11 -> 44
_SHOE_CATEGORY = re.compile(
    r"shoe|footwear|sandal|slide|boot|sneaker|pump|heel|wedge|stiletto|slingback|lace", re.I
)
_UK_LABEL = re.compile(r"^(?:uk\s*)?(\d{1,2})$", re.I)

_derive_sizes_before_uk = derive_sizes


def _uk_to_eu(product, sizes):
    if not isinstance(sizes, list) or not sizes:
        return sizes
    if str(product.get("gender") or "").strip().lower() != "women":
        return sizes
    if not _SHOE_CATEGORY.search(str(product.get("category") or "")):
        return sizes
    labels = []
    for item in sizes:
        label = item.get("size") if isinstance(item, dict) else item
        match = _UK_LABEL.match(str(label or "").strip())
        if not match or match.group(1) not in UK_TO_EU:
            return sizes  # koi bhi size UK jaisa nahi (jaise 38) -> kuch mat badlo
        labels.append(match.group(1))
    converted = []
    for item, uk in zip(sizes, labels):
        eu = UK_TO_EU[uk]
        converted.append({**item, "size": eu} if isinstance(item, dict) else eu)
    return converted


def derive_sizes(product):
    return _uk_to_eu(product, _derive_sizes_before_uk(product))
