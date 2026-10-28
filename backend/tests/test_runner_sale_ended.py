import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import runner


def raw(*brands):
    return json.dumps([{"brand": b, "product_url": f"https://x/{i}"} for i, b in enumerate(brands)]).encode()


def setup_function(_):
    runner.BRAND_SCAN_STATUS.clear()


def test_no_sale_brand_is_accepted():
    runner.BRAND_SCAN_STATUS["wearcocoon"] = "no_sale_detected"
    assert runner.brands_all_no_sale(raw("Wear Cocoon", "Wear Cocoon")) is True


def test_sale_detected_keeps_safety():
    runner.BRAND_SCAN_STATUS["wearcocoon"] = "sale_detected"
    assert runner.brands_all_no_sale(raw("Wear Cocoon")) is False


def test_unknown_brand_keeps_safety():
    runner.BRAND_SCAN_STATUS["wearcocoon"] = "no_sale_detected"
    assert runner.brands_all_no_sale(raw("Other Brand")) is False


def test_mixed_brands_need_all_no_sale():
    runner.BRAND_SCAN_STATUS["a"] = "no_sale_detected"
    runner.BRAND_SCAN_STATUS["b"] = "sale_detected"
    assert runner.brands_all_no_sale(raw("A", "B")) is False


def test_scan_missing_or_bad_file_keeps_safety():
    assert runner.brands_all_no_sale(raw("Wear Cocoon")) is False
    runner.BRAND_SCAN_STATUS["wearcocoon"] = "no_sale_detected"
    assert runner.brands_all_no_sale(None) is False
    assert runner.brands_all_no_sale(b"not json") is False


def test_dict_file_format():
    runner.BRAND_SCAN_STATUS["wearcocoon"] = "no_sale_detected"
    data = json.dumps({"products": [{"brand": "Wear Cocoon"}]}).encode()
    assert runner.brands_all_no_sale(data) is True
