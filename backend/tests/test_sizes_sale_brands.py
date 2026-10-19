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


from shopify_scraper import build_sizes as _ethnc_build_sizes
from shopify_sale_scraper import build_sizes as _sale_build_sizes


def _variant(**kw):
    base = {"available": True, "price": "500.00", "compare_at_price": "1000.00"}
    base.update(kw)
    return base


def test_women_sizes_option_is_found():
    product = {
        "options": [{"name": "Women Sizes"}],
        "variants": [_variant(option1="Small"), _variant(option1="Medium", available=False)],
    }
    assert _sale_build_sizes(product) == [
        {"size": "Small", "available": True},
        {"size": "Medium", "available": False},
    ]


def test_colour_option_is_not_mistaken_for_size():
    product = {
        "options": [{"name": "Men Color"}, {"name": "Men Sizes"}],
        "variants": [_variant(option1="Blue", option2="Large"), _variant(option1="Red", option2="Large")],
    }
    assert _sale_build_sizes(product) == [{"size": "Large", "available": True}]


def test_sale_scraper_uses_the_same_function():
    assert _sale_build_sizes is _ethnc_build_sizes
