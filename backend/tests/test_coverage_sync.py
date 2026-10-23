import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import db_sync


def test_coverage_reports_go_to_kv(tmp_path, monkeypatch):
    monkeypatch.setattr(db_sync, "DATA_DIR", tmp_path)
    report = {"brand": "Gul Ahmed", "official_total": 10, "ours_total": 8}
    (tmp_path / "coverage_gulahmed.json").write_text(json.dumps(report), encoding="utf-8")
    (tmp_path / "coverage_broken.json").write_text("[1, 2]", encoding="utf-8")

    _rows, _runs, kv = db_sync._collect()

    assert kv["coverage_gulahmed"] == report
    assert "coverage_broken" not in kv


def test_no_coverage_files_is_fine(tmp_path, monkeypatch):
    monkeypatch.setattr(db_sync, "DATA_DIR", tmp_path)
    _rows, _runs, kv = db_sync._collect()
    assert not [k for k in kv if k.startswith("coverage_")]
