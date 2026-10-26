try:
    from backend import product_images
except ImportError:
    import product_images

JS = '{"variants":[{"id":1,"option1":"S","available":false},{"id":2,"option1":"M","available":true},{"id":3,"option1":"L","available":true}]}'


def test_pick_variant_prefers_selected_size():
    assert product_images.pick_variant(JS, "L") == 3


def test_pick_variant_falls_back_to_first_available():
    assert product_images.pick_variant(JS, "S") == 2
    assert product_images.pick_variant(JS, None) == 2


def test_pick_variant_none_when_nothing_available():
    assert product_images.pick_variant('{"variants":[{"id":1,"option1":"S","available":false}]}', "S") is None
    assert product_images.pick_variant("not json", "S") is None
    assert product_images.pick_variant(None, "S") is None


def test_cart_url_and_origin():
    assert product_images.origin_of("https://x.com/products/a?y=1") == "https://x.com"
    assert product_images.cart_url("https://x.com", [2, 3]) == "https://x.com/cart/2:1,3:1"
