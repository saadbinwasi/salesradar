try:
    from backend.shopify_scraper import build_sizes
except ImportError:  # pragma: no cover
    from shopify_scraper import build_sizes


def variant(size, colour, available, price="450.00", compare="1290.00"):
    return {
        "option1": size,
        "option2": colour,
        "available": available,
        "price": price,
        "compare_at_price": compare,
    }


OPTIONS = [{"name": "SIZE"}, {"name": "Color"}]


def test_size_is_available_if_any_colour_has_stock():
    product = {
        "options": OPTIONS,
        "variants": [
            variant("S", "Red", True),
            variant("S", "Blue", False),
            variant("M", "Red", False),
            variant("M", "Blue", False),
        ],
    }
    assert build_sizes(product) == [
        {"size": "S", "available": True},
        {"size": "M", "available": False},
    ]


def test_order_of_sizes_is_kept():
    product = {
        "options": OPTIONS,
        "variants": [variant(s, "Red", True) for s in ("XS", "S", "M", "L")],
    }
    assert [x["size"] for x in build_sizes(product)] == ["XS", "S", "M", "L"]


def test_no_size_option_gives_none():
    product = {"options": [{"name": "Color"}], "variants": [variant("x", "Red", True)]}
    assert build_sizes(product) is None


def test_in_stock_size_without_discount_is_not_counted():
    product = {
        "options": OPTIONS,
        "variants": [variant("S", "Red", True, price="1290.00", compare="1290.00")],
    }
    assert build_sizes(product) == [{"size": "S", "available": False}]
