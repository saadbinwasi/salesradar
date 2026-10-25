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


from khaadi_sizes import attach_sizes, parse_sizes, product_id_from_url


def _item(pid, label, sold_out=False):
    cls = "options-select out-of-stock" if sold_out else "options-select"
    extra = ' disabled=""' if sold_out else ' instock=""'
    return ('<div class="size-item"><input class="%s" data-pid="%s"%s/>'
            '<span class="edit-size-checked"> %s </span></div>' % (cls, pid, extra, label))


def _block(*items, out_of_stock=False):
    note = '<div class="availability-msg">Item is currently Out of Stock</div>' if out_of_stock else ""
    return ('<div class="attribute color-size-attr"><label class="size">Size</label>'
            '<div class="size-item-wrapper">' + "".join(items) + "</div>" + note + "</div>")


COLOR = '<div class="attribute color-size-attr"><label>Color</label></div>'


def _page(*blocks):
    return "<html>" + COLOR + "".join(blocks) + "</html>"


class _Response:
    def __init__(self, status_code, text):
        self.status_code = status_code
        self.text = text


class _Session:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def get(self, url, timeout=30):
        self.calls.append(url)
        status, text = self.pages.get(url, (403, ""))
        return _Response(status, text)


def test_product_id_comes_from_the_url():
    assert product_id_from_url("https://pk.khaadi.com/kurta/1-26-216-A-C2-VG_MULTI.html?x=1") == "1-26-216-A-C2-VG_MULTI"


def test_only_the_first_block_counts_and_sold_out_is_marked():
    html = _page(
        _block(_item("P1", "XS"), _item("P1", "S", sold_out=True)),
        _block(_item("1001939309", "XL")),
    )
    assert parse_sizes(html, "P1") == [
        {"size": "XS", "available": True},
        {"size": "S", "available": False},
    ]


def test_foreign_first_block_is_not_guessed():
    assert parse_sizes(_page(_block(_item("999", "XL"))), "P1") is None


def test_empty_own_block_with_out_of_stock_hides_the_product():
    html = _page(_block(out_of_stock=True), _block(_item("1001", "XL")))
    assert parse_sizes(html, "P1") == [{"size": "Sold out", "available": False}]


def test_page_without_size_block_gives_none():
    assert parse_sizes("<html>pants</html>", "P1") is None
    assert parse_sizes("", "P1") is None


def test_fabrics_are_checked_but_only_sold_out_ones_keep_their_sizes():
    urls = ["https://pk.khaadi.com/f/F%d.html" % n for n in (1, 2, 3)]
    products = [{"category": "Fabrics", "product_url": u} for u in urls]
    session = _Session({
        urls[0]: (200, _page(_block(_item("F1", "3PC")))),
        urls[1]: (200, _page(_block(out_of_stock=True))),
        urls[2]: (200, _page(_block(_item("F3", "2PC", sold_out=True)))),
    })
    attach_sizes(products, session, delay=0, workers=1)

    assert session.calls == urls
    assert products[0]["sizes"] == [{"size": "3PC", "available": True}]
    assert products[1]["sizes"] == [{"size": "Sold out", "available": False}]
    assert products[2]["sizes"] == [{"size": "2PC", "available": False}]


def test_attach_keeps_failed_pages_and_stops_after_repeated_failures():
    ok = "https://pk.khaadi.com/a/P1.html"
    products = [
        {"category": "Ready To Wear", "product_url": ok},
        {"category": "Other", "product_url": "https://pk.khaadi.com/b/P2.html"},
        {"category": "Other", "product_url": "https://pk.khaadi.com/b/P3.html"},
        {"category": "Other", "product_url": "https://pk.khaadi.com/b/P4.html"},
    ]
    session = _Session({ok: (200, _page(_block(_item("P1", "M"))))})
    stats = attach_sizes(products, session, delay=0, workers=1, max_failures_in_row=2)

    assert products[0]["sizes"] == [{"size": "M", "available": True}]
    assert all("sizes" not in product for product in products[1:])
    assert (stats["with_sizes"], stats["failed"], stats["skipped"]) == (1, 2, 1)
    assert stats["stopped_early"] is True
