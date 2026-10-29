
import json
import os
from pathlib import Path

import requests


BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
REPORT_FILE = BASE_DIR / "discovered_sales.json"


def load_webhook():
    env_value = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    if env_value:
        return env_value

    if not ENV_FILE.exists():
        raise RuntimeError(".env file not found.")

    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key == "SLACK_WEBHOOK_URL":
            return value

    raise RuntimeError("SLACK_WEBHOOK_URL is missing from .env.")


def main():
    webhook = load_webhook()

    if not webhook.startswith("https://hooks.slack.com/"):
        raise RuntimeError("Slack webhook URL format is invalid.")

    if not REPORT_FILE.exists():
        raise RuntimeError("discovered_sales.json not found.")

    with REPORT_FILE.open("r", encoding="utf-8") as file:
        report = json.load(file)

    brands = report.get("brands", [])

    if not isinstance(brands, list):
        raise RuntimeError(
            "Unexpected report format: brands must be a list."
        )

    active = []
    failed = []
    checked_without_sale = []

    for brand in brands:
        if not isinstance(brand, dict):
            continue

        name = str(
            brand.get("brand_name")
            or brand.get("brand")
            or brand.get("name")
            or "Unknown brand"
        )

        status = str(brand.get("status") or "").lower()
        error = str(brand.get("error") or "Reason not provided")

        links = brand.get("sale_links", [])
        link_count = len(links) if isinstance(links, list) else 0

        # Failed scans may retain links from previous successful scans.
        # Never count those links as confirmed results for this scan.
        if status == "check_failed":
            failed.append((name, error))

        elif status == "sale_detected":
            active.append((name, link_count))

        elif status == "no_sale_detected":
            checked_without_sale.append(name)

        else:
            failed.append(
                (name, f"Unknown status: {status or 'missing'}")
            )

    generated = (
        report.get("generated_at")
        or report.get("last_updated")
        or "Timestamp not available"
    )

    lines = [
        "*Sales Radar — Brand Scan Report*",
        f"Report generated (UTC): {generated}",
        f"Brands checked: {len(brands)}",
        f"Sale-related links found: {len(active)}",
        (
            "No sale-related links on successful scans: "
            f"{len(checked_without_sale)}"
        ),
        f"Scan failed / status unknown: {len(failed)}",
        "",
    ]

    if active:
        lines.append(
            "*Sale-related links found "
            "(not confirmation of active discounts):*"
        )

        for name, count in active:
            lines.append(f"• {name} — {count} links")

        lines.append("")

    if checked_without_sale:
        lines.append("*No sale-related links on successful scans:*")

        for name in checked_without_sale[:20]:
            lines.append(f"• {name}")

        lines.append("")

    if failed:
        lines.append(
            "*Scan failed / status unknown — "
            "old links may be retained:*"
        )

        for name, error in failed[:20]:
            # Keep each error readable in Slack.
            error = " ".join(error.split())

            # Slack has a message size limit; avoid oversized individual errors.
            max_error_length = 700
            if len(error) > max_error_length:
                error = error[:max_error_length] + "... [truncated]"

            lines.append(f"• {name} — {error}")

        lines.append("")

    lines.append(
        "_Note: Sale-related links do not prove that product discounts "
        "are currently active. Failed scans are unknown, not confirmed "
        "inactive sales. Old links may be retained after a failed scan._"
    )

    message = "\n".join(lines)

    try:
        response = requests.post(
            webhook,
            json={"text": message},
            timeout=20,
        )

        if response.status_code == 200 and response.text.strip() == "ok":
            print("SUCCESS: Daily Sales Radar report sent to Slack.")
        else:
            print(
                "ERROR: Slack rejected the report. "
                f"HTTP status: {response.status_code}. "
                "Response body hidden."
            )

    except requests.RequestException as exc:
        print(
            "ERROR: Could not send report to Slack "
            f"({type(exc).__name__}). Webhook URL hidden."
        )


if __name__ == "__main__":
    main()
