try:
    from backend.main import sizes_in_stock
except ImportError:  # pragma: no cover
    from main import sizes_in_stock


def test_product_without_sizes_is_kept():
    assert sizes_in_stock({"title": "x"})
    assert sizes_in_stock({"sizes": None})
    assert sizes_in_stock({"sizes": []})


def test_product_with_one_size_in_stock_is_kept():
    sizes = [{"size": "S", "available": False}, {"size": "M", "available": True}]
    assert sizes_in_stock({"sizes": sizes})


def test_product_with_every_size_sold_out_is_hidden():
    sizes = [{"size": "S", "available": False}, {"size": "M", "available": False}]
    assert not sizes_in_stock({"sizes": sizes})
