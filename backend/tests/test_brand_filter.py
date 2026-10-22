from fastapi.testclient import TestClient

try:
    from backend import main
except ImportError:  # script-style import
    import main


def _p(pid, brand):
    return {
        "id": pid,
        "brand": brand,
        "title": f"{brand} item {pid}",
        "category": "Shirts",
        "gender": "women",
        "price": 1000,
        "original_price": 2000,
        "url": f"https://example.com/{brand.lower()}/{pid}",
    }


SAMPLE = [_p("1", "Outfitters"), _p("2", "Outfitters"), _p("3", "Furor"), _p("4", "Khaadi")]


def _brands(monkeypatch, query):
    monkeypatch.setattr(main, "get_live_products", lambda: list(SAMPLE))
    data = TestClient(main.app).get("/api/sale-products?" + query).json()
    return data["total_products"], {item["brand"] for item in data["products"]}


def test_single_brand_still_works(monkeypatch):
    total, brands = _brands(monkeypatch, "brand=Outfitters&limit=50")
    assert total == 2
    assert brands == {"Outfitters"}


def test_several_brands_are_combined(monkeypatch):
    total, brands = _brands(monkeypatch, "brand=Outfitters,Khaadi&limit=50")
    assert total == 3
    assert brands == {"Outfitters", "Khaadi"}
