"""Slack ko runner ka haal bhejta hai.

python slack_notify.py start   -> "runner chal gaya"
python slack_notify.py finish  -> run ka nateeja (Neon ke latest run se)
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except Exception:
    pass

PKT = timezone(timedelta(hours=5))
ICONS = {"ok": "✅", "partial": "⚠️", "failed": "❌", "rejected_drop": "🛑", "no_update": "➖"}


def post(text):
    url = os.environ.get("SLACK_WEBHOOK_URL", "").strip()

    if not url:
        print("[slack] SLACK_WEBHOOK_URL nahi mila, skip.")
        return

    try:
        import requests

        response = requests.post(url, json={"text": text}, timeout=20)
        print("[slack] bhej diya:", response.status_code)
    except Exception as exc:
        print("[slack] fail:", exc)


def run_link():
    server = os.environ.get("GITHUB_SERVER_URL")
    repo = os.environ.get("GITHUB_REPOSITORY")
    run_id = os.environ.get("GITHUB_RUN_ID")

    if server and repo and run_id:
        return f"{server}/{repo}/actions/runs/{run_id}"

    return ""


_FILE_NAMES = {
    "gulahmed": "Gul Ahmed",
    "generation": "Generation",
    "limelight": "Limelight",
    "junaidjamshed": "J.",
    "jj": "J.",
    "ethnc": "Ethnc",
    "lulusar": "Lulusar",
    "image": "Image",
    "cocoon": "Wear Cocoon",
    "maryum": "Maryum & Maria",
}


def _brand_from_file(name):
    import re

    stem = re.sub(r"\.json$", "", str(name).lower())
    flat = re.sub(r"[^a-z]", "", stem)

    for key, pretty in _FILE_NAMES.items():
        if key in flat:
            return pretty

    guess = re.sub(r"[_\-]+", " ", re.sub(r"_?products$", "", stem)).strip().title()
    return guess or str(name)


def _multi_brand_lines(step, products, olds):
    """Ek step mein kai brands hon to har brand ki apni line."""
    status = step.get("status") or "?"
    icon = ICONS.get(status, "•")
    lines = []

    for name, new in products.items():
        old = olds.get(name)
        if step.get("status") == "rejected_drop" and "rejected_files" in step:
            status = "rejected_drop" if name in step["rejected_files"] else "ok"
            icon = ICONS[status]
        if isinstance(new, int) and isinstance(old, int) and old != new:
            counts = f"{old}→{new}"
        else:
            counts = f"{new}"

        row_icon = ICONS["partial"] if (status == "ok" and new == 0) else icon
        lines.append(f"{row_icon} {_brand_from_file(name)}: {status} ({counts})")

    tracking = step.get("tracking") or {}
    extra = []
    if tracking.get("new"):
        extra.append(f"+{tracking['new']} naye")
    if tracking.get("removed"):
        extra.append(f"-{tracking['removed']} hate")
    if extra:
        lines.append("      ↳ " + ", ".join(extra) + " (in sab ko milakar)")

    return "\n".join(lines)


def step_line(step):
    label = step.get("label") or step.get("step") or "?"
    status = step.get("status") or "?"
    multi = step.get("products") or {}
    if len(multi) > 1:
        return _multi_brand_lines(step, multi, step.get("old_counts") or {})

    line = f"{ICONS.get(status, '•')} {label}: {status}"

    products = step.get("products") or {}
    olds = step.get("old_counts") or {}
    new_total = sum(v for v in products.values() if isinstance(v, int))
    old_total = sum(v for v in olds.values() if isinstance(v, int))

    if products:
        counts = f"{old_total}→{new_total}" if old_total else f"{new_total}"
        extra = []
        tracking = step.get("tracking") or {}

        if tracking.get("new"):
            extra.append(f"+{tracking['new']} naye")

        if tracking.get("removed"):
            extra.append(f"-{tracking['removed']} hate")

        line += f" ({counts}" + (", " + ", ".join(extra) if extra else "") + ")"

    summary = step.get("summary")

    if summary:
        line += f" ({summary.get('sale_detected', 0)}/{summary.get('total', 0)} brands par sale)"

    return line


def alert_lines(step):
    """Step ke alerts (jaise Khaadi sizes) Slack ki alag lines mein."""
    return [f"      ⚠️ {note}" for note in (step.get("alerts") or []) if note]


def start():
    link = run_link()
    text = ":rocket: *SaleRadar runner chal gaya* (GitHub Actions). Lagbhag 10 minute lagenge."

    if link:
        text += f" <{link}|Live log>"

    post(text)


def finish():
    link = run_link()
    job_status = os.environ.get("JOB_STATUS", "")
    fresh_minutes = int(os.environ.get("FRESH_MINUTES", "120"))
    run = None
    active = removed = None

    try:
        import db

        with db.connect() as conn:
            row = conn.execute(
                "select data from runs order by started_at desc limit 1"
            ).fetchone()
            run = row[0] if row else None
            active = conn.execute(
                "select count(*) from products where status='active'"
            ).fetchone()[0]
            removed = conn.execute(
                "select count(*) from products where status='removed'"
            ).fetchone()[0]
    except Exception as exc:
        print("[slack] Neon se run nahi padh saka:", exc)

    finished = None

    if isinstance(run, dict):
        try:
            finished = datetime.fromisoformat(run.get("finished_at"))
        except Exception:
            finished = None

    is_fresh = bool(
        finished
        and datetime.now(timezone.utc) - finished <= timedelta(minutes=fresh_minutes)
    )

    if not is_fresh:
        text = ":x: *SaleRadar runner:* is run ka natija Neon mein nahi mila."
        if job_status:
            text += f" (job status: {job_status})"
        if link:
            text += f" <{link}|Log dekhein>"
        post(text)
        return

    overall = run.get("overall", "?")
    head = {"ok": ":white_check_mark:", "partial": ":warning:", "failed": ":x:"}.get(overall, ":grey_question:")
    lines = [
        f"{head} *SaleRadar runner khatam* — {overall} "
        f"({run.get('duration_seconds', 0)}s, {finished.astimezone(PKT).strftime('%d %b %H:%M')} PKT)"
    ]
    khaadi_note = False

    for step in run.get("steps", []):
        lines.append(step_line(step))
        lines.extend(alert_lines(step))
        error = str(step.get("error") or "")

        if "region badal" in error:
            khaadi_note = True
        elif step.get("status") in ("failed", "rejected_drop") and error:
            lines.append(f"      ↳ {error[:140]}")

    if khaadi_note:
        lines.append(
            "ℹ️ Khaadi GitHub se nahi chalta (Pakistani IP chahiye). "
            "Mac par `update_khaadi.command` double-click karein."
        )

    if active is not None:
        lines.append(f"Tracked products: *{active}* active, {removed} removed")

    if link:
        lines.append(f"<{link}|GitHub log>")

    post("\n".join(lines))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""

    try:
        {"start": start, "finish": finish}[mode]()
    except KeyError:
        print("Istemal: python slack_notify.py start|finish")
    except Exception as exc:
        print("[slack] unexpected:", exc)
