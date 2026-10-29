import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

import main


def make(title, category, gender):
    return {
        "title": title, "category": category, "gender": gender, "brand": "X",
        "product_type": "", "price": 100.0, "original_price": 200.0,
        "discount_percentage": 50,
    }


SAMPLE = [
    make("Cotton Shirt", "Shirts", "men"),
    make("Graphic Tee", "T-Shirts", "men"),
    make("Sport Polo", "Polo", "men"),
    make("Denim Pants", "Jeans", "men"),
    make("Linen Trousers", "Trousers", "men"),
    make("Winter Jacket", "Jackets", "men"),
    make("Leather Wallet", "Wallets", "men"),
    make("Formal Shirt", "Shirts", "women"),
    make("Wide Jeans", "Jeans", "women"),
]


def client_with(monkeypatch, products):
    monkeypatch.setattr(main, "get_live_products", lambda: list(products))
    return TestClient(main.app)


def categories_of(client, gender_id):
    tree = client.get("/api/menu-tree").json()
    return {
        cat["name"]: cat
        for gender in tree["genders"] if gender["id"] == gender_id
        for cat in gender["categories"]
    }


def total(client, **params):
    return client.get("/api/sale-products", params={**params, "limit": 1}).json()["total_products"]


def test_men_small_categories_are_grouped(monkeypatch):
    cats = categories_of(client_with(monkeypatch, SAMPLE), "men")
    assert "Shirts & Tops" in cats
    assert "Bottoms" in cats
    lowered = {name.lower() for name in cats}
    for gone in ("Shirts", "T-Shirts", "Polo", "Jeans", "Trousers"):
        assert gone.lower() not in lowered
    assert "Wallets" in cats  # kisi group mein nahi, to alag rehta hai
    child_names = {child["name"].lower() for child in cats["Shirts & Tops"]["children"]}
    assert {"shirts", "t-shirts", "polo"} <= child_names


def test_group_and_child_counts_match_the_list(monkeypatch):
    client = client_with(monkeypatch, SAMPLE)
    cats = categories_of(client, "men")
    for name in ("Shirts & Tops", "Bottoms"):
        node = cats[name]
        assert total(client, gender="men", category=name) == node["count"]
        for child in node["children"]:
            assert child["as"] == "category"
            assert total(client, gender="men", category=child["name"]) == child["count"]


def test_group_needs_two_members_per_gender(monkeypatch):
    cats = categories_of(client_with(monkeypatch, SAMPLE), "women")
    assert {"Shirts", "Jeans"} <= set(cats)
    assert "Shirts & Tops" not in cats
    assert "Bottoms" not in cats


def test_group_needs_at_least_two_members(monkeypatch):
    only_one = [make("Linen Trousers", "Trousers", "men")]
    cats = categories_of(client_with(monkeypatch, only_one), "men")
    assert "Trousers" in cats
    assert "Bottoms" not in cats


WOMEN = [
    make("Wide Trousers", "Trousers", "women"),
    make("Cotton Pants", "Pants", "women"),
    make("Embroidered Dupatta", "Dupatta", "women"),
    make("Lawn Shalwar", "Shalwar", "women"),
    make("Modest Abaya", "Modest Wear", "women"),
    make("Mens Trousers", "Trousers", "men"),
    make("Mens Jeans", "Jeans", "men"),
]


def test_women_have_their_own_groups(monkeypatch):
    client = client_with(monkeypatch, WOMEN)
    cats = categories_of(client, "women")
    assert "Bottoms" in cats
    assert "Eastern" in cats
    assert "Modest Wear" in cats  # alag row rehti hai
    assert {child["name"].lower() for child in cats["Eastern"]["children"]} == {"dupatta", "shalwar"}
    for name in ("Bottoms", "Eastern"):
        assert total(client, gender="women", category=name) == cats[name]["count"]


def test_same_group_name_uses_each_genders_own_members(monkeypatch):
    client = client_with(monkeypatch, WOMEN)
    men = categories_of(client, "men")
    women = categories_of(client, "women")
    assert "Bottoms" in men
    assert total(client, gender="men", category="Bottoms") == men["Bottoms"]["count"]
    assert total(client, gender="women", category="Bottoms") == women["Bottoms"]["count"]


KIDS = [
    make("Kids Shirt", "Shirts", "kids"),
    make("Kids Tee", "T-Shirts", "kids"),
    make("Kids Hoodie", "Hoodies", "kids"),
    make("Kids Trouser", "Trousers", "kids"),
    make("Kids Jeans", "Jeans", "kids"),
    make("Kids Shalwar", "Shalwar", "kids"),
    make("Kids Modest", "Modest Wear", "kids"),
    make("Kids Sandal", "Sandals", "kids"),
    make("Kids Footwear", "Footwear", "kids"),
    make("Kids Jacket", "Jackets", "kids"),
    make("Kids Dress", "Dresses", "kids"),
]


def test_kids_have_their_own_groups(monkeypatch):
    client = client_with(monkeypatch, KIDS)
    cats = categories_of(client, "kids")
    for name in ("Shirts & Tops", "Bottoms", "Eastern", "Shoes"):
        assert name in cats
    assert "Dresses" in cats  # kisi group mein nahi, alag row
    # Kids: Jackets + Hoodies ab "Winter & Layers" group mein hain
    assert "Winter & Layers" in cats
    assert "Jackets" not in cats
    assert {"Hoodies", "Jackets"} <= {c["name"] for c in cats["Winter & Layers"]["children"]}
    for name in ("Shirts & Tops", "Bottoms", "Eastern", "Shoes", "Winter & Layers"):
        assert total(client, gender="kids", category=name) == cats[name]["count"]
        for child in cats[name]["children"]:
            assert total(client, gender="kids", category=child["name"]) == child["count"]
