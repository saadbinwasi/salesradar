from fastapi.testclient import TestClient

try:
    from backend import main
except ImportError:  # script-style import
    import main


def _p(pid, sizes):
    item = {
        "id": pid,
        "brand": "Outfitters",
        "title": f"item {pid}",
        "category": "Shirts",
        "gender": "women",
        "price": 1000,
        "original_price": 2000,
        "url": f"https://example.com/{pid}",
    }
    if sizes is not None:
        item["sizes"] = [{"size": name, "available": ok} for name, ok in sizes]
    return item


SAMPLE = [
    _p("1", [("S", True), ("M", True)]),
    _p("2", [("L", True)]),
    _p("3", [("M", False)]),
    _p("4", None),
]


def _ids(monkeypatch, query):
    monkeypatch.setattr(main, "get_live_products", lambda: list(SAMPLE))
    data = TestClient(main.app).get("/api/sale-products?limit=50" + query).json()
    return data["total_products"], {item["id"] for item in data["products"]}


def test_no_size_filter_keeps_everything(monkeypatch):
    total, ids = _ids(monkeypatch, "")
    assert total == 4


def test_single_size_only_available_ones(monkeypatch):
    total, ids = _ids(monkeypatch, "&size=M")
    assert ids == {"1"}


def test_several_sizes_are_combined(monkeypatch):
    total, ids = _ids(monkeypatch, "&size=S,L")
    assert ids == {"1", "2"}


def test_size_is_case_insensitive_and_unknown_hidden(monkeypatch):
    total, ids = _ids(monkeypatch, "&size=m")
    assert ids == {"1"}
    assert "4" not in ids
