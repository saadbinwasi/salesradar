from backend.category_rules import (
    MENS_UNSTITCHED,
    WOMENS_UNSTITCHED,
    apply_category_rules,
    display_category,
)


def test_khaadi_fabrics_go_to_womens_unstitched():
    for raw in ("Fabrics", "fabrics", "FABRIC"):
        product = {"brand": "Khaadi", "category": raw, "gender": "Women"}
        assert display_category(product) == WOMENS_UNSTITCHED


def test_fabrics_of_other_brands_untouched():
    product = {"brand": "Someone", "category": "Fabrics", "gender": "Women"}
    assert display_category(product) == "Fabrics"


def test_plain_unstitched_is_renamed():
    product = {"brand": "X", "category": "Unstitched", "gender": "Women"}
    assert display_category(product) == WOMENS_UNSTITCHED


def test_sapphire_mens_unstitched():
    product = {"brand": "Sapphire", "category": "Men's Unstitched", "gender": "Men"}
    assert display_category(product) == MENS_UNSTITCHED


def test_men_gender_goes_to_mens_unstitched():
    product = {"brand": "Khaadi", "category": "Fabrics", "gender": "Men"}
    assert display_category(product) == MENS_UNSTITCHED


def test_maryum_maria_collections_are_womens_unstitched():
    for raw in (
        "Luxury Unstitched 38",
        "Eid Edit Unstitched Lawn",
        "EID LUXURY LAWN-24'FORMAL WEAR-Lawn",
        "IZARA\u201925",
        "Golden Hour Vol 2",
        "Kaar",
        "AKS Monochromatic",
        "SIA",
    ):
        product = {"brand": "Maryum & Maria", "category": raw, "gender": "Women"}
        assert display_category(product) == WOMENS_UNSTITCHED, raw


def test_other_categories_untouched():
    for raw in ("Ready To Wear", "T-Shirts", "Other", "Fynora", None):
        assert display_category({"brand": "X", "category": raw}) == raw


def test_apply_keeps_original_and_does_not_mutate():
    products = [
        {"brand": "Khaadi", "category": "Fabrics", "gender": "Women"},
        {"brand": "X", "category": "Shirts"},
    ]
    out = apply_category_rules(products)
    assert out[0]["category"] == WOMENS_UNSTITCHED
    assert out[0]["original_category"] == "Fabrics"
    assert out[1] is products[1]
    assert products[0]["category"] == "Fabrics"
