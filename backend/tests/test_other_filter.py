try:
    from backend.main import product_matches_group
except ImportError:  # pragma: no cover
    from main import product_matches_group


def test_other_filter_does_not_match_product_type_other():
    pants = {"title": "Cambric Pants", "category": "Pants", "product_type": "Other", "gender": "Women"}
    assert not product_matches_group(pants, "Other")
    assert product_matches_group(pants, "Pants")


def test_other_filter_matches_real_other_items():
    perfume = {"title": "Urban Grove", "category": "Other", "product_type": "Other", "gender": "Women"}
    assert product_matches_group(perfume, "Other")
