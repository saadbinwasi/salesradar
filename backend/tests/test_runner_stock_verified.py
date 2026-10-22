import json

from runner import stock_verified_raw


def test_verified_flag_is_read_from_dict_files():
    assert stock_verified_raw(json.dumps({"stock_verified": True, "products": []}).encode())
    assert not stock_verified_raw(json.dumps({"products": []}).encode())
    assert not stock_verified_raw(json.dumps({"stock_verified": False}).encode())


def test_verified_flag_is_false_for_lists_and_garbage():
    assert not stock_verified_raw(json.dumps([{"id": 1}]).encode())
    assert not stock_verified_raw(b"not json")
