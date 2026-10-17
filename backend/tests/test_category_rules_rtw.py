from backend.category_rules import READY_TO_WEAR, display_category


def test_pret_collections_go_to_ready_to_wear():
    for raw in (
        "Ready To Wear",
        "Suits",
        "Kurtas",
        "Pret Aurura\u201925",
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
        "Serein",
        "CEIL-25",
    ):
        product = {"brand": "X", "category": raw, "gender": "Women"}
        assert display_category(product) == READY_TO_WEAR, raw


def test_serene_stays_luxury_not_ready_to_wear():
    product = {"brand": "Maryum & Maria", "category": "Serene", "gender": "Women"}
    assert display_category(product) != READY_TO_WEAR
