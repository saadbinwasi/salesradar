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


def test_groups_are_for_men_only(monkeypatch):
    cats = categories_of(client_with(monkeypatch, SAMPLE), "women")
    assert {"Shirts", "Jeans"} <= set(cats)
    assert "Shirts & Tops" not in cats
    assert "Bottoms" not in cats


def test_group_needs_at_least_two_members(monkeypatch):
    only_one = [make("Linen Trousers", "Trousers", "men")]
    cats = categories_of(client_with(monkeypatch, only_one), "men")
    assert "Trousers" in cats
    assert "Bottoms" not in cats
