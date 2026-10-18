from backend.category_rules import READY_TO_WEAR, WOMENS_UNSTITCHED, display_category


def khaadi(category, title, url):
    return {"brand": "Khaadi", "category": category, "title": title, "product_url": url, "gender": "Women"}


def test_tailored_title_in_fabrics_goes_to_ready_to_wear():
    p = khaadi("Fabrics", "Floral Tailored 3-Piece", "https://pk.khaadi.com/floral-tailored-3-piece/T-CHD09B-R-VG_MULTI.html")
    assert display_category(p) == READY_TO_WEAR


def test_t_prefix_id_alone_is_enough():
    p = khaadi("Fabrics", "Printed 3-Piece", "https://pk.khaadi.com/printed-3-piece/T-A22-26-201FC1-VG_MULTI.html")
    assert display_category(p) == READY_TO_WEAR


def test_tailored_in_other_goes_to_ready_to_wear():
    p = khaadi("Other", "Cambric Tailored 3-piece", "https://pk.khaadi.com/cambric-tailored-3-piece/T-A11-26-217FD1-VG_MULTI.html")
    assert display_category(p) == READY_TO_WEAR


def test_normal_khaadi_fabric_stays_unstitched():
    p = khaadi("Fabrics", "3-Piece Printed Lawn Suit", "https://pk.khaadi.com/3-piece-printed-lawn-suit/A12-26-220-BFE.html")
    assert display_category(p) == WOMENS_UNSTITCHED


def test_other_brands_are_not_touched():
    p = {"brand": "Sapphire", "category": "Fabrics", "title": "Tailored Suit", "product_url": "https://x.com/T-1.html", "gender": "Women"}
    assert display_category(p) != READY_TO_WEAR
