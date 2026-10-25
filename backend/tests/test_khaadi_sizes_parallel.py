import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import khaadi_sizes  # noqa: E402


def _products(n):
    return [{"product_url": f"u{i}", "category": "x"} for i in range(n)]


def _fake(monkeypatch, fail=()):
    calls = []

    def fake_fetch(session, url, **kwargs):
        calls.append(url)
        if url in fail:
            return False, None
        return True, [{"size": "S", "available": True}]

    monkeypatch.setattr(khaadi_sizes, "fetch_sizes", fake_fetch)
    return calls


def test_every_product_gets_sizes(monkeypatch):
    _fake(monkeypatch)
    products = _products(60)
    stats = khaadi_sizes.attach_sizes(products, None, delay=0, workers=4)
    assert stats["checked"] == 60 and stats["with_sizes"] == 60
    assert not stats["stopped_early"]
    assert all(p["sizes"] for p in products)


def test_product_without_url_is_skipped(monkeypatch):
    _fake(monkeypatch)
    products = _products(3) + [{"product_url": ""}]
    stats = khaadi_sizes.attach_sizes(products, None, delay=0, workers=4)
    assert stats["skipped"] == 1 and stats["checked"] == 3


def test_stops_after_failures_in_a_row(monkeypatch):
    calls = _fake(monkeypatch, fail={f"u{i}" for i in range(100)})
    products = _products(100)
    stats = khaadi_sizes.attach_sizes(
        products, None, delay=0, workers=1, max_failures_in_row=8
    )
    assert stats["stopped_early"] and stats["failed"] == 8 and len(calls) == 8
    assert stats["checked"] + stats["skipped"] == 100
    assert not any("sizes" in p for p in products)


def test_parallel_failures_also_stop(monkeypatch):
    calls = _fake(monkeypatch, fail={f"u{i}" for i in range(100)})
    stats = khaadi_sizes.attach_sizes(
        _products(100), None, delay=0, workers=4, max_failures_in_row=8
    )
    assert stats["stopped_early"] and len(calls) < 20
    assert stats["checked"] + stats["skipped"] == 100


def test_bad_env_value_falls_back(monkeypatch):
    _fake(monkeypatch)
    monkeypatch.setenv("KHAADI_SIZE_WORKERS", "abc")
    stats = khaadi_sizes.attach_sizes(_products(3), None, delay=0)
    assert stats["checked"] == 3
