from backend import outfitters_scraper as o

BASE = "https://outfitters.com.pk/collections/"


def test_unisex_product_is_unisex_in_any_collection():
    assert o.get_gender("Unisex Fleece Hoodie", "Hoodies", BASE + "men-special-prices-new-styles-added") == "Unisex"
    assert o.get_gender("Hoodie", "Unisex Hoodies", BASE + "women-special-prices-new-styles-added") == "Unisex"


def test_normal_products_keep_their_gender():
    assert o.get_gender("Crew Neck T-Shirt", "T-Shirts", BASE + "women-special-prices-new-styles-added") == "Women"
    assert o.get_gender("Crew Neck T-Shirt", "T-Shirts", BASE + "men-special-prices-new-styles-added") == "Men"
    assert o.get_gender("T-Shirt", "T-Shirts", BASE + "toddler-boy-t-shirts-sale") == "Kids"
