import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main


def test_admin_coverage_reads_local_files(tmp_path, monkeypatch):
    monkeypatch.setattr(main.datastore, "use_db", lambda: False)
    monkeypatch.setattr(main, "ADMIN_PRODUCTS_STATE_FILE", tmp_path / "products_state.json")
    (tmp_path / "coverage_b.json").write_text(json.dumps({"brand": "B"}), encoding="utf-8")
    (tmp_path / "coverage_a.json").write_text(json.dumps({"brand": "A"}), encoding="utf-8")
    (tmp_path / "coverage_bad.json").write_text("not json", encoding="utf-8")

    result = main.admin_coverage(None)

    assert [r["brand"] for r in result["reports"]] == ["A", "B"]


def test_admin_coverage_needs_admin_key():
    import pytest
    from fastapi import HTTPException

    with pytest.raises(HTTPException):
        main.require_admin("galat-key")
