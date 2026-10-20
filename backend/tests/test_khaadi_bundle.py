try:
    import khaadi_sizes as ks
except ImportError:
    from backend import khaadi_sizes as ks

MSG = '<div class="availability-msg availability-msg-bundled-product" style="color:red">Item is currently Out of Stock</div>'


def box(pid, sizes, wrap=True):
    items = ""
    for name, ok in sizes:
        cls = "options-select" + ("" if ok else " out-of-stock")
        dis = "" if ok else " disabled"
        items += f'<div class="size-item"><input type="radio" class="{cls}" data-pid="{pid}"{dis}>{name}</div>'
    inner = f'<div class="size-item-wrapper">{items}</div>'
    return f'<div class="color-size-attr">{inner}</div>' if wrap else inner


def test_own_block_in_stock():
    html = box("A", [("S", True), ("M", False)])
    assert ks.parse_sizes(html, "A") == [{"size": "S", "available": True}, {"size": "M", "available": False}]


def test_bundle_title_out_of_stock_partner_in_stock_is_sold_out():
    html = MSG + box("999", [("S", True), ("M", True)])
    assert ks.parse_sizes(html, "A") == ks.SOLD_OUT_MARK


def test_foreign_block_without_message_is_unknown():
    assert ks.parse_sizes(box("999", [("S", True)]), "A") is None


def test_own_block_wins_over_partner_message():
    html = box("A", [("S", True)]) + MSG
    assert ks.parse_sizes(html, "A") == [{"size": "S", "available": True}]


def test_wrapper_without_color_size_attr_is_found():
    html = box("A", [("0XS", False)], wrap=False)
    assert ks.parse_sizes(html, "A") == [{"size": "0XS", "available": False}]


def test_no_block_and_no_message_is_none():
    assert ks.parse_sizes("<html></html>", "A") is None


def test_sizes_for_category_keeps_fabric_sizes():
    sizes = [{"size": "3PC", "available": True}]
    assert ks._sizes_for_category("fabrics", sizes) == sizes


class _Resp:
    status_code = 200

    def __init__(self, text):
        self.text = text


class _Session:
    def get(self, url, timeout=30):
        return _Resp(box("F1", [("3PC", True), ("2PC", False)]))


def test_attach_sizes_keeps_fabric_boxes():
    products = [{"category": "Fabrics", "product_url": "https://pk.khaadi.com/x/F1.html"}]
    ks.attach_sizes(products, _Session(), delay=0)
    assert products[0]["sizes"] == [{"size": "3PC", "available": True}, {"size": "2PC", "available": False}]
