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


def filter_sizes(product):
    """Product ke available sizes ka canonical set (size filter ke liye)."""
    result = set()
    for item in derive_sizes(product):
        if isinstance(item, dict) and item.get("available"):
            result.update(canonical_sizes(item.get("size")))
    return result
