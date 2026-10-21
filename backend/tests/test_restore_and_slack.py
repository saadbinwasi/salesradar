import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import runner
import slack_notify


def _sz(*flags):
    return [{"size": s, "available": a} for s, a in zip("SML", flags)]


def test_restore_keeps_only_in_stock_products():
    raw = json.dumps({"total_products": 3, "products": [
        {"title": "in", "sizes": _sz(False, True, False)},
        {"title": "sold out", "sizes": _sz(False, False, False)},
        {"title": "no sizes data"},
    ]}).encode()
    out = json.loads(runner.keep_in_stock_only(raw))
    assert [p["title"] for p in out["products"]] == ["in", "no sizes data"]
    assert out["total_products"] == 2


def test_restore_handles_list_and_garbage():
    raw = json.dumps([{"sizes": _sz(False, False, False)}, {"sizes": _sz(True, False, False)}]).encode()
    assert len(json.loads(runner.keep_in_stock_only(raw))) == 1
    assert runner.keep_in_stock_only(b"not json") == b"not json"


def test_slack_one_line_per_brand():
    step = {
        "label": "J. + Image + Wear Cocoon",
        "status": "ok",
        "products": {"junaidjamshed_products.json": 474, "image_products.json": 0, "cocoon_products.json": 12},
        "old_counts": {"junaidjamshed_products.json": 470, "image_products.json": 0, "cocoon_products.json": 0},
        "tracking": {"new": 16, "removed": 12},
    }
    lines = slack_notify.step_line(step).split("\n")
    assert lines[0].startswith("✅ J.: ok (470→474)")
    assert lines[1].startswith("⚠️ Image: ok (0)")
    assert lines[2].startswith("✅ Wear Cocoon: ok (0→12)")
    assert "+16 naye" in lines[3] and "-12 hate" in lines[3]
    assert " + " not in slack_notify.step_line(step)


def test_slack_single_file_step_unchanged():
    line = slack_notify.step_line({"label": "Khaadi", "status": "ok", "products": {"khaadi_products.json": 100}, "old_counts": {}})
    assert line.startswith("✅ Khaadi: ok (100")
