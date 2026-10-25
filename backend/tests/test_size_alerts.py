import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import runner  # noqa: E402
import slack_notify  # noqa: E402

KHAADI = "khaadi_scraper.py"


def _log(**changes):
    stats = {"checked": 1300, "with_sizes": 1290, "no_sizes": 10,
             "failed": 0, "skipped": 0, "stopped_early": False}
    stats.update(changes)
    return f"Sizes: 50 pages checked...\nSizes: {stats}\nMissing products check: {{'failed': 0}}\n"


def test_clean_run_has_no_alert():
    assert runner.size_alerts(KHAADI, _log()) == []


def test_many_failed_pages_raise_one_alert():
    notes = runner.size_alerts(KHAADI, _log(failed=12))
    assert len(notes) == 1 and "12" in notes[0]


def test_a_couple_of_failed_pages_stay_quiet():
    assert runner.size_alerts(KHAADI, _log(failed=2)) == []


def test_stopped_early_raises_an_alert():
    notes = runner.size_alerts(KHAADI, _log(stopped_early=True, failed=8))
    assert len(notes) == 1 and "ruk" in notes[0]


def test_other_scripts_are_ignored():
    assert runner.size_alerts("sapphire_scraper.py", _log(failed=50)) == []


def test_missing_or_broken_line_gives_no_alert():
    assert runner.size_alerts(KHAADI, "") == []
    assert runner.size_alerts(KHAADI, "Sizes: {broken") == []


def test_full_script_path_works():
    assert len(runner.size_alerts("/x/y/khaadi_scraper.py", _log(failed=9))) == 1


def test_slack_alert_lines():
    lines = slack_notify.alert_lines({"alerts": ["abc"]})
    assert len(lines) == 1 and "abc" in lines[0]


def test_slack_alert_lines_empty():
    assert slack_notify.alert_lines({}) == []
    assert slack_notify.alert_lines({"alerts": None}) == []
