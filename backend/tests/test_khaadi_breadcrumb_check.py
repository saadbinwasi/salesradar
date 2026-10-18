import pytest

from backend import khaadi_scraper as ks


def test_ready_to_wear_breadcrumb():
    assert ks.breadcrumb_verdict("Home Ready To Wear By Collection Khaas: Eid Floral 3-Piece Set") == "R"
    assert ks.breadcrumb_verdict("Home Sale Ready To Wear Kurta") == "R"


def test_fabrics_breadcrumb():
    assert ks.breadcrumb_verdict("Home Fabrics 3 Piece") == "F"
    assert ks.breadcrumb_verdict("Home Now Happening Fabrics 3 Piece") == "F"
    assert ks.breadcrumb_verdict("") == "?"


def test_cached_result_needs_no_network(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("network nahi chalna chahiye")
    monkeypatch.setattr(ks.requests, "get", boom)
    monkeypatch.setitem(ks.PAGE_CHECKS, "ZZ-CACHED-R.html", "R")
    monkeypatch.setitem(ks.PAGE_CHECKS, "ZZ-CACHED-F.html", "F")
    assert ks.confirm_fabric_category("https://pk.khaadi.com/x/ZZ-CACHED-R.html", "ZZ-CACHED-R.html") == "Ready To Wear"
    assert ks.confirm_fabric_category("https://pk.khaadi.com/x/ZZ-CACHED-F.html", "ZZ-CACHED-F.html") == "Fabrics"


def test_failed_fetch_keeps_fabrics(monkeypatch):
    monkeypatch.setattr(ks, "fetch_breadcrumb_verdict", lambda url: None)
    assert ks.confirm_fabric_category("https://pk.khaadi.com/x/ZZ-NEW.html", "ZZ-NEW.html") == "Fabrics"
