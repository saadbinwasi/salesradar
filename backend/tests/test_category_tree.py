import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from category_tree import build_category_tree, display_state  # noqa: E402


def prod(brand, category, original=None, title="T"):
    item = {"brand": brand, "category": category, "title": title, "price": 100}
    if original:
        item["original_category"] = original
    return item


def test_counts_and_flow():
    products = [
        prod("Gul Ahmed", "Women's Unstitched", "Unstitched"),
        prod("Gul Ahmed", "Women's Unstitched", "Unstitched"),
        prod("Gul Ahmed", "Men's Unstitched", "Unstitched"),
        prod("Gul Ahmed", "Shirts"),
        prod("Limelight", "Ready To Wear", "RTW"),
    ]
    tree = build_category_tree(products)
    assert tree["total_products"] == 5
    assert [b["brand"] for b in tree["brands"]] == ["Gul Ahmed", "Limelight"]

    gul = tree["brands"][0]
    unstitched = next(c for c in gul["cats"] if c["raw"] == "Unstitched")
    assert unstitched["count"] == 3
    assert {t["display"]: t["count"] for t in unstitched["targets"]} == {
        "Women's Unstitched": 2, "Men's Unstitched": 1,
    }
    assert {d["name"]: d["count"] for d in tree["displays"]}["Shirts"] == 1


def test_states_and_attention():
    assert display_state("Ready To Wear") == "ok"
    assert display_state("Other") == "bad"
    assert display_state("") == "bad"
    assert display_state("Capes") == "new"
    tree = build_category_tree([prod("B", "Capes"), prod("B", "Other"), prod("B", "Jeans")])
    assert tree["attention"] == {"new": 1, "bad": 1}


def test_samples_capped_and_empty_input():
    tree = build_category_tree([prod("B", "Jeans", title=str(i)) for i in range(10)])
    assert len(tree["brands"][0]["cats"][0]["targets"][0]["samples"]) == 3
    empty = build_category_tree([])
    assert empty["total_products"] == 0 and empty["brands"] == []
