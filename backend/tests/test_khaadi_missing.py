import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import khaadi_sizes as ks  # noqa: E402

SOLD = [{"size": "Sold out", "available": False}]


class _Resp:
    def __init__(self, status, text):
        self.status_code = status
        self.text = text


class _Session:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def get(self, url, timeout=30):
        self.calls.append(url)
        status, text = self.pages.get(url, (404, ""))
        return _Resp(status, text)


def _url(pid):
    return "https://pk.khaadi.com/x/" + pid + ".html"


def _sold_page():
    return ('<div class="color-size-attr"><div class="size-item-wrapper"></div>'
            '<div class="availability-msg">Item is currently Out of Stock</div></div>')


def _size_page(pid, name="S", ok=True):
    cls = "options-select" + ("" if ok else " out-of-stock")
    dis = "" if ok else " disabled"
    return ('<div class="color-size-attr"><div class="size-item-wrapper"><div class="size-item">'
            '<input type="radio" class="' + cls + '" data-pid="' + pid + '"' + dis + '>' + name +
            '</div></div></div>')


def _prod(pid, **extra):
    return {"brand": "Khaadi", "title": pid, "product_url": _url(pid), "category": "Ready To Wear", **extra}


def test_only_sold_out_missing_products_are_carried():
    a, b, c, d, e, f, g = ("A-VG_MULTI", "B-VG_MULTI", "C-VG_MULTI", "D-VG_MULTI",
                           "E-VG_MULTI", "F-VG_MULTI", "G-VG_MULTI")
    previous = [
        _prod(a),
        _prod(b),
        _prod(c),
        _prod(d),
        _prod(e, carried_sold_out=True),
        _prod(f, sizes=SOLD),
        _prod(g, category="Fabrics"),
    ]
    session = _Session({
        _url(b): (200, _sold_page()),
        _url(c): (200, _size_page(c)),
        _url(g): (200, _size_page(g, "3PC", ok=False)),
    })
    carried, stats = ks.carry_sold_out_missing(previous, {_url(a)}, session, delay=0)

    assert session.calls == [_url(b), _url(c), _url(d), _url(g)]
    assert [p["product_url"] for p in carried] == [_url(b), _url(g)]
    assert carried[0]["sizes"] == SOLD and carried[0]["carried_sold_out"] is True
    assert carried[1]["sizes"] == [{"size": "3PC", "available": False}]
    assert stats["carried"] == 2 and stats["still_in_stock"] == 1 and stats["failed"] == 1
    assert "sizes" not in previous[1] and "carried_sold_out" not in previous[1]


def test_time_limit_stops_checking():
    session = _Session({_url("B-VG_MULTI"): (200, _sold_page())})
    carried, stats = ks.carry_sold_out_missing([_prod("B-VG_MULTI")], set(), session, delay=0, max_seconds=-1)
    assert carried == [] and session.calls == [] and stats["stopped_early"] is True


def test_scraper_uses_the_check():
    text = (Path(__file__).resolve().parents[1] / "khaadi_scraper.py").read_text()
    assert "carry_sold_out_missing(" in text and "products.extend(carried)" in text
