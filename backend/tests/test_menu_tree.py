import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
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
    make("Graphic T-Shirt", "T-Shirts", "men"),
    make("Sport Polo", "POLO", "Men"),
    make("Embroidered 3 Piece Suit", "Ready To Wear", "women"),
    make("Two Piece Co-ord Set", "Ready To Wear", "women"),
    make("Lawn Unstitched", "Women's Unstitched", "women"),
    make("Formal Shirt", "Shirts", "women"),
    make("Kids Dress", "Dresses", "kids"),
    make("Mystery", "Other", "men, women"),
]


def check_tree_matches_list(client, tree, top=None):
    for gender in tree["genders"]:
        r = client.get("/api/sale-products", params={"gender": gender["id"], "limit": 1})
        assert r.json()["total_products"] == gender["count"], gender["id"]
        for cat in gender["categories"][:top]:
            params = {"gender": gender["id"], "category": cat["name"], "limit": 1}
            r = client.get("/api/sale-products", params=params)
            assert r.json()["total_products"] == cat["count"], (gender["id"], cat["name"])
            for child in cat.get("children", []):
                if child.get("as") == "category":
                    child_params = {"gender": gender["id"], "category": child["name"], "limit": 1}
                else:
                    child_params = {**params, "rtw_type": child["name"]}
                r = client.get("/api/sale-products", params=child_params)
                assert r.json()["total_products"] == child["count"], (gender["id"], cat["name"], child["name"])


@pytest.fixture()
def client(monkeypatch):
    return TestClient(main.app)


def test_menu_counts_match_list_on_sample(client, monkeypatch):
    monkeypatch.setattr(main, "get_live_products", lambda: list(SAMPLE))
    tree = client.get("/api/menu-tree").json()
    assert tree["total"] == len(SAMPLE)
    by_id = {g["id"]: g for g in tree["genders"]}
    assert by_id["men"]["count"] == 3
    assert by_id["women"]["count"] == 4
    assert by_id["kids"]["count"] == 1
    assert sum(g["count"] for g in tree["genders"]) == len(SAMPLE) - 1  # "men, women" kisi mein nahi
    women_names = [c["name"] for c in by_id["women"]["categories"]]
    assert "Women's Unstitched" in women_names
    assert "Women's Unstitched" not in [c["name"] for c in by_id["men"]["categories"]]
    counts = [c["count"] for c in by_id["women"]["categories"]]
    assert counts == sorted(counts, reverse=True)
    rtw = [c for c in by_id["women"]["categories"] if c["name"] == "Ready To Wear"][0]
    assert sum(child["count"] for child in rtw["children"]) == rtw["count"]
    check_tree_matches_list(client, tree)


def test_menu_counts_match_list_on_real_data(client, monkeypatch):
    cached = main.get_live_products()
    if not cached:
        pytest.skip("local data files maujood nahi")
    monkeypatch.setattr(main, "get_live_products", lambda: list(cached))
    tree = client.get("/api/menu-tree").json()
    top = None if os.environ.get("MENU_FULL") else 5
    check_tree_matches_list(client, tree, top=top)
