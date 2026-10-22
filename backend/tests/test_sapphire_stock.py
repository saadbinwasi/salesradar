from backend import sapphire_sizes as z

KURTA = """
<div class="pdp-sizes"><div class="size-item type-item"><span class="size-checked">Regular Fit</span></div></div>
<div class="itemType pdp-sizes d-flex">
 <div class="size-item-wrap"><div class="size-item"><span data-stock-status="">S</span></div></div>
 <div class="size-item-wrap"><div class="size-item qv-not-available"><span data-stock-status="SOLD OUT">XL</span></div></div>
</div>
"""
DUPATTA_SOLD = '<button class="btn notify-btn" id="notify">Notify me when available</button>'
DUPATTA_OK = '<button class="btn add-to-cart">Add to Bag</button>'


def test_reads_every_pdp_sizes_box():
    sizes = z.parse_sizes(KURTA)
    assert sizes == [{"size": "S", "available": True}, {"size": "XL", "available": False}]


def test_no_sizes_returns_none():
    assert z.parse_sizes(DUPATTA_SOLD) is None


def test_one_size_stock_uses_notify_button():
    assert z.page_in_stock(DUPATTA_SOLD) is False
    assert z.page_in_stock(DUPATTA_OK) is True


def test_drop_unavailable_keeps_only_confirmed_in_stock():
    items = [{"id": 1, "in_stock": True}, {"id": 2, "in_stock": False}, {"id": 3}]
    kept, dropped = z.drop_unavailable(items)
    assert [p["id"] for p in kept] == [1] and dropped == 2


def test_page_in_stock_hidden_disabled_button_is_sold_out():
    from sapphire_sizes import page_in_stock

    sold_out = (
        '<p class="badge-wrapper sold-out-badge sold-out"><span class="span-sold-out">SOLD OUT</span></p>'
        '<div class="add-to-cart-btn d-none"><button class="add-to-cart btn" disabled>Add to Bag</button></div>'
    )
    hidden_only = '<div class="add-to-cart-btn d-none"><button class="add-to-cart btn">Add to Bag</button></div>'
    disabled_only = '<div class="add-to-cart-btn"><button class="add-to-cart btn" disabled>Add to Bag</button></div>'
    in_stock = '<div class="add-to-cart-btn"><button class="add-to-cart btn">Add to Bag</button></div>'
    assert page_in_stock(sold_out) is False
    assert page_in_stock(hidden_only) is False
    assert page_in_stock(disabled_only) is False
    assert page_in_stock(in_stock) is True
