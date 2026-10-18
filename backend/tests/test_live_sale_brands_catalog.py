from backend import main


def _brand(name):
    return {"name": name, "sale_links": [], "sale_categories": []}


def test_catalog_only_brand_is_added(monkeypatch):
    monkeypatch.setattr(main, "_discovered_brand_records_base", lambda: [_brand("Khaadi")])
    monkeypatch.setattr(
        main, "get_live_products",
        lambda: [
            {"brand": "Khaadi", "product_url": "https://pk.khaadi.com/a.html", "discount_percentage": 20},
            {"brand": "Furor", "product_url": "https://furorjeans.com/products/x", "discount_percentage": 30, "last_checked": "2026-10-18"},
            {"brand": "Furor", "product_url": "https://furorjeans.com/products/y", "discount_percentage": 50},
        ],
    )
    records = main.get_discovered_brand_records()
    assert [b["name"] for b in records] == ["Khaadi", "Furor"]
    furor = records[1]
    assert furor["is_live_sale"] is True
    assert furor["homepage"] == "https://furorjeans.com"
    assert furor["discount_percentage"] is None
    assert [l["url"] for l in furor["sale_links"]] == ["https://furorjeans.com/collections/sale"]
    assert furor["sale_categories"] == ["Sale"]


def test_brand_without_catalog_products_is_hidden(monkeypatch):
    monkeypatch.setattr(
        main, "_discovered_brand_records_base",
        lambda: [_brand("Khaadi"), _brand("Gul Ahmed"), _brand("Wear Cocoon")],
    )
    monkeypatch.setattr(
        main, "get_live_products",
        lambda: [{"brand": "khaadi", "product_url": "https://pk.khaadi.com/a.html"}],
    )
    assert [b["name"] for b in main.get_discovered_brand_records()] == ["Khaadi"]


def test_empty_catalog_keeps_discovery_list(monkeypatch):
    monkeypatch.setattr(main, "_discovered_brand_records_base", lambda: [_brand("Khaadi"), _brand("Gul Ahmed")])
    monkeypatch.setattr(main, "get_live_products", lambda: [])
    assert [b["name"] for b in main.get_discovered_brand_records()] == ["Khaadi", "Gul Ahmed"]
