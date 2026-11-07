"""Sale khatam confirm hone par gayab products foran removed; baqi files par purana 2-run rule."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import runner  # noqa: E402

NAME = "cocoon_products.json"
BRAND = "Wear Cocoon"


def setup(tmp_path, monkeypatch, active, seen, ended):
    monkeypatch.setattr(runner, "BASE_DIR", tmp_path)
    state_file = tmp_path / "products_state.json"
    monkeypatch.setattr(runner, "PRODUCTS_STATE_FILE", state_file)
    monkeypatch.setattr(runner, "_SALE_ENDED_FILES", {NAME} if ended else set())
    items = {
        f"{BRAND}|https://x/p{i}": {
            "brand": BRAND,
            "product_url": f"https://x/p{i}",
            "source_file": NAME,
            "status": "active",
            "missing_runs": 0,
        }
        for i in range(active)
    }
    state_file.write_text(json.dumps({"products": items}), encoding="utf-8")
    write_file(tmp_path, seen)
    return state_file


def write_file(tmp_path, seen):
    products = [
        {"brand": BRAND, "product_url": f"https://x/p{i}", "title": "t"} for i in range(seen)
    ]
    (tmp_path / NAME).write_text(json.dumps({"products": products}), encoding="utf-8")


def states(state_file):
    products = json.loads(state_file.read_text(encoding="utf-8"))["products"]
    return {k: v["status"] for k, v in products.items()}


def count(state_file, status):
    return sum(1 for s in states(state_file).values() if s == status)


def test_big_drop_with_ok_scraper_removes_missing(tmp_path, monkeypatch):
    sf = setup(tmp_path, monkeypatch, active=20, seen=2, ended=False)
    runner.track_products([NAME])
    assert count(sf, "active") == 2  # scraper ok tha: bada drop manzoor, purane hat gaye
    assert count(sf, "removed") == 18


def test_sale_ended_big_drop_removes_missing_in_one_run(tmp_path, monkeypatch):
    sf = setup(tmp_path, monkeypatch, active=20, seen=2, ended=True)
    runner.track_products([NAME])
    assert count(sf, "removed") == 18
    assert count(sf, "active") == 2


def test_sale_ended_small_drop_also_removes_in_one_run(tmp_path, monkeypatch):
    sf = setup(tmp_path, monkeypatch, active=20, seen=18, ended=True)
    runner.track_products([NAME])
    assert count(sf, "removed") == 2
    assert count(sf, "active") == 18


def test_normal_missing_still_needs_two_runs(tmp_path, monkeypatch):
    sf = setup(tmp_path, monkeypatch, active=20, seen=18, ended=False)
    runner.track_products([NAME])
    assert count(sf, "removed") == 0
    assert count(sf, "active") == 20
    runner.track_products([NAME])
    assert count(sf, "removed") == 2
    assert count(sf, "active") == 18


def test_empty_file_removes_nothing(tmp_path, monkeypatch):
    sf = setup(tmp_path, monkeypatch, active=20, seen=0, ended=False)
    runner.track_products([NAME])
    assert count(sf, "active") == 20
