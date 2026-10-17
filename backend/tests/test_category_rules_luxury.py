from backend.category_rules import LUXURY_WEAR, display_category


def test_maryum_maria_formal_bridal_go_to_luxury_wear():
    for raw in (
        "ADAAB'FORMAL WEAR-Fancy",
        "MEHR O MAAH'BRIDAL WEAR-Fancy",
        "Formal Edit 42",
        "Husn",
        "Serene",
        "Bridal Collection'BRIDAL WEAR-Fancy",
        "Khamaaj",
        "Rani Celeste",
        "RIWAYAT-FORMAL-WEAR",
        "ZAMANI BEGUM\u2019FORMAL WEAR-Fancy",
        "Resplendent Collection'FORMAL WEAR-Fancy",
        "PARIZAY-24'FORMAL WEAR-Fancy",
        "Gulshan-e-Makhmal",
    ):
        product = {"brand": "Maryum & Maria", "category": raw, "gender": "Women"}
        assert display_category(product) == LUXURY_WEAR, raw


def test_luxury_unstitched_is_not_luxury_wear():
    product = {"brand": "Maryum & Maria", "category": "Luxury Unstitched", "gender": "Women"}
    assert display_category(product) != LUXURY_WEAR
