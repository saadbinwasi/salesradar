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


from sapphire_sizes import attach_sizes, parse_sizes


def _wrap(label, sold_out=False, status=""):
    cls = "size-item qv-not-available" if sold_out else "size-item"
    status = "SOLD OUT" if sold_out else status
    return ('<div class="size-item-wrap"><div class="%s"><input class="options-select"/></div>'
            '<span class="" data-stock-status="%s"> %s </span></div>' % (cls, status, label))


def _page(*wraps):
    return '<html><div class="itemType pdp-sizes d-flex">' + "".join(wraps) + "</div></html>"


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
        status, text = self.pages.get(url, (404, ""))
        return _Response(status, text)


def test_parse_sizes_reads_labels_and_stock():
    html = _page(_wrap("XS"), _wrap("S", status="LAST FEW ITEMS"), _wrap("XL", sold_out=True))
    assert parse_sizes(html) == [
        {"size": "XS", "available": True},
        {"size": "S", "available": True},
        {"size": "XL", "available": False},
    ]


def test_parse_sizes_is_none_without_size_block():
    assert parse_sizes("<html><body>dupatta</body></html>") is None
    assert parse_sizes("") is None


def test_attach_sizes_skips_unstitched_and_keeps_failed_pages():
    products = [
        {"category": "Unstitched", "product_url": "u1"},
        {"category": "Ready To Wear", "product_url": "r1"},
        {"category": "Ready To Wear", "product_url": "r2"},
        {"category": "Ready To Wear", "product_url": "r3"},
    ]
    session = _Session({
        "r1": (200, _page(_wrap("M"), _wrap("L", sold_out=True))),
        "r2": (200, "<html>dupatta</html>"),
    })
    stats = attach_sizes(products, session, delay=0)

    assert "u1" not in session.calls
    assert products[1]["sizes"] == [{"size": "M", "available": True}, {"size": "L", "available": False}]
    assert products[2]["sizes"] is None
    assert "sizes" not in products[3]
    assert "sizes" not in products[0]
    assert (stats["with_sizes"], stats["no_sizes"], stats["failed"], stats["skipped"]) == (1, 1, 1, 1)
