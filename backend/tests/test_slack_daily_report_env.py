import pytest

try:
    import slack_daily_report as sdr
except ImportError:  # pragma: no cover
    from backend import slack_daily_report as sdr


def test_webhook_comes_from_environment(monkeypatch, tmp_path):
    monkeypatch.setattr(sdr, "ENV_FILE", tmp_path / "missing.env")
    monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/services/T/B/X")
    assert sdr.load_webhook() == "https://hooks.slack.com/services/T/B/X"


def test_webhook_falls_back_to_env_file(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text('SLACK_WEBHOOK_URL="https://hooks.slack.com/services/A/B/C"\n')
    monkeypatch.setattr(sdr, "ENV_FILE", env_file)
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
    assert sdr.load_webhook() == "https://hooks.slack.com/services/A/B/C"


def test_webhook_missing_everywhere_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(sdr, "ENV_FILE", tmp_path / "missing.env")
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
    with pytest.raises(RuntimeError):
        sdr.load_webhook()
