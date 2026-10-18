from backend.category_rules import READY_TO_WEAR, WOMENS_UNSTITCHED, display_category


def khaadi(title, url, category="Fabrics"):
    return {"brand": "Khaadi", "category": category, "title": title, "product_url": url, "gender": "Women"}


def test_floral_set_without_hint_goes_to_ready_to_wear():
    p = khaadi("Floral 3-Piece Set", "https://pk.khaadi.com/floral-3-piece-set/2-26-108-F-A-VG_MULTI.html")
    assert display_category(p) == READY_TO_WEAR


def test_silk_suit_without_hint_goes_to_ready_to_wear():
    p = khaadi("Silk 3-Piece Suit", "https://pk.khaadi.com/silk-3-piece-suit/5-26-103-F-D-VG_MULTI.html?x=1")
    assert display_category(p) == READY_TO_WEAR


def test_other_khaadi_fabrics_stay_unstitched():
    p = khaadi("Fabrics 3 Piece", "https://pk.khaadi.com/fabrics-3-piece/A33-26-201FF2-E-VG_MULTI.html")
    assert display_category(p) == WOMENS_UNSTITCHED
