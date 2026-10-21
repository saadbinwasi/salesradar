import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import discover_brands
import outfitters_scraper as osc


def test_outfitters_links_are_men_women_menu_links(monkeypatch):
    found = {
        "Men": [
            {"label": "View All", "url": "https://outfitters.com.pk/collections/men-special-prices-new-styles-added", "kind": "view_all"},
            {"label": "60% off & Beyond", "url": "https://outfitters.com.pk/collections/men-last-chance-60-off-beyond", "kind": "last_chance"},
        ],
        "Women": [
            {"label": "View All", "url": "https://outfitters.com.pk/collections/women-special-prices-new-styles-added", "kind": "view_all"},
        ],
    }
    monkeypatch.setattr(osc, "create_session", lambda: object())
    monkeypatch.setattr(osc, "discover_menu_sale_collections", lambda s: ([], found))

    links = discover_brands.outfitters_menu_sale_links()

    assert [(l["gender"], l["link_text"]) for l in links] == [
        ("Men", "View All"), ("Men", "60% off & Beyond"), ("Women", "View All"),
    ]
    assert all(l["url"].startswith("https://outfitters.com.pk/collections/") for l in links)


def test_menu_failure_returns_empty_so_old_links_stay(monkeypatch):
    def boom(session):
        raise RuntimeError("menu nahi mila")

    monkeypatch.setattr(osc, "create_session", lambda: object())
    monkeypatch.setattr(osc, "discover_menu_sale_collections", boom)
    assert discover_brands.outfitters_menu_sale_links() == []
