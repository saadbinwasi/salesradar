import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import runner  # noqa: E402


def test_nothing_is_printed_outside_github_actions(monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    runner.echo_line("khaadi_scraper.py", "Sizes: 50 pages checked...\n")
    assert capsys.readouterr().out == ""


def test_line_is_printed_with_script_name_on_github_actions(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.delenv("RUNNER_ECHO", raising=False)
    runner.echo_line("khaadi_scraper.py", "Sizes: 50 pages checked...\n")
    assert capsys.readouterr().out == "[khaadi_scraper] Sizes: 50 pages checked...\n"


def test_blank_lines_are_skipped_and_echo_can_be_switched_off(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    runner.echo_line("khaadi_scraper.py", "   \n")
    assert capsys.readouterr().out == ""
    monkeypatch.setenv("RUNNER_ECHO", "0")
    runner.echo_line("khaadi_scraper.py", "hello\n")
    assert capsys.readouterr().out == ""
