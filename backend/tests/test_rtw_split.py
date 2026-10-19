try:
    from backend.category_rules import apply_category_rules
except ImportError:
    from category_rules import apply_category_rules


def cat(title, category="Ready To Wear", brand="X"):
    out = apply_category_rules([{"title": title, "category": category, "brand": brand}])
    return out[0]["category"]


def test_each_item_gets_its_own_category():
    assert cat("Cambric Culottes") == "Culottes"
    assert cat("Embroidered Dupatta") == "Dupatta"
    assert cat("Black Dyed Cambric Screen Print Shalwar") == "Shalwar"
    assert cat("Straight Pants") == "Pants"
    assert cat("Cotton Trousers") == "Trousers"
    assert cat("Printed Pajama") == "Pajama"
    assert cat("Wide Leg Palazzo") == "Palazzo"
    assert cat("Basic Capri") == "Capri"
    assert cat("Palazzo Pants") == "Palazzo"
    assert cat("Knit Tights (Pret)") == "Tights"
    assert cat("Jersey Leggings") == "Leggings"
    assert cat("Embroidered Gharara") == "Gharara"
    assert cat("Printed Sharara") == "Sharara"


def test_suits_and_sets_stay_ready_to_wear():
    assert cat("3 Piece Suit with Dupatta") == "Ready To Wear"
    assert cat("Kurta Shalwar") == "Ready To Wear"
    assert cat("Regular Fit Co-Ord Set") == "Ready To Wear"
    assert cat("Yarn Dyed Tunic") == "Ready To Wear"
    assert cat("Shirt and Trouser") == "Ready To Wear"
    assert cat("Dupatta and Shalwar") == "Ready To Wear"
    assert cat("Gharara Dupatta Set") == "Ready To Wear"


def test_other_categories_untouched():
    assert cat("Dupatta", category="Shirts") == "Shirts"
    assert cat("Pants", category="Trousers") == "Trousers"
