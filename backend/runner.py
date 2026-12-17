"""
SaleRadar runner
----------------
Ek hi jagah se: brand scan -> product scrapers -> catalog build.
Har run ka record run_history.json mein, aur scheduler_state.json mein
agla run kab hai / abhi kya chal raha hai.

Usage (backend folder se, venv ke saath):
    python runner.py                          # loop: har INTERVAL_HOURS mein sab kuch
    python runner.py --once                   # ek baar sab kuch chalao aur ruk jao
    python runner.py --once --only brands,catalog
"""

import argparse
import os
import subprocess
import sys
import time
import threading
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from discover_brands import (  # noqa: E402
    SCAN_INTERVAL_HOURS,
    read_json,
    scan_all_brands,
    write_json,
)

STATE_FILE = BASE_DIR / "scheduler_state.json"
HISTORY_FILE = BASE_DIR / "run_history.json"

INTERVAL_HOURS = SCAN_INTERVAL_HOURS
MAX_HISTORY_RUNS = 100
SCRIPT_TIMEOUT_SECONDS = 40 * 60
# Scrapers that open every product page need longer than the default.
SCRIPT_TIMEOUTS = {"sapphire_scraper.py": 60 * 60, "khaadi_scraper.py": 90 * 60}
PAUSE_BETWEEN_SCRAPERS_SECONDS = 20
VALID_STEPS = {"brands", "products", "catalog"}

PRODUCT_SCRAPERS = [
    {
        "label": "Furor",
        "script": "furor_scraper.py",
        "outputs": ["furor_products.json"],
    },
    {
        "label": "Sapphire",
        "script": "sapphire_scraper.py",
        "outputs": ["sapphire_products.json"],
    },
    {
        "label": "Khaadi",
        "script": "khaadi_scraper.py",
        "outputs": ["khaadi_products.json"],
    },
    {
        "label": "Outfitters",
        "script": "outfitters_scraper.py",
        "outputs": ["outfitters_products.json"],
    },
    {
        "label": "LAMA",
        "script": "lama_scraper.py",
        "outputs": ["lama_products.json"],
    },
    {
        "label": "ETHNC + Lulusar",
        "script": "shopify_scraper.py",
        "outputs": ["ethnc_products.json", "lulusar_products.json",
            "image_products.json",
            "cocoon_products.json"],
    },
    {
        "label": "Maryum & Maria",
        "script": "maryum_maria_scraper.py",
        "outputs": ["maryum_maria_products.json"],
    },
    {
        "label": "Gul Ahmed + Generation + Limelight",
        "script": "shopify_sale_scraper.py",
        "outputs": [
            "gulahmed_products.json",
            "generation_products.json",
            "limelight_products.json",
            "junaidjamshed_products.json",
            "sowears_products.json",
            "bonanza_satrangi_products.json",
            "breakout_products.json",
            "mariab_products.json",
            "edenrobe_products.json",
            "alkaram_products.json",
            "sanasafinaz_products.json",
            "beechtree_products.json",
            "diners_products.json",
            "amiradnan_products.json",
            "thehijabcompany_products.json",
        ],
    },
    # NOTE: Lulusar ke feed mein abhi compare_at_price nahi, isliye 0 products
    # normal hain. Sale lagte hi (compare_at_price ke saath) khud aa jayenge.
]


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def utc_now():
    return datetime.now(timezone.utc)


def parse_iso(value):
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed


def file_mtime(name):
    try:
        return (BASE_DIR / name).stat().st_mtime
    except OSError:
        return None


def count_products(name):
    data = read_json(BASE_DIR / name, None)

    if isinstance(data, list):
        return len(data)

    if isinstance(data, dict) and isinstance(data.get("products"), list):
        return len(data["products"])

    return None


def stock_verified_raw(raw):
    """True agar JSON file mein scraper ne "stock_verified": true likha ho."""
    import json as _json

    try:
        data = _json.loads(raw.decode("utf-8"))
    except Exception:
        return False

    return isinstance(data, dict) and data.get("stock_verified") is True


def update_state(**fields):
    state = read_json(STATE_FILE, {})

    if not isinstance(state, dict):
        state = {}

    state.update(fields)
    state["updated_at"] = utc_now().isoformat()
    write_json(STATE_FILE, state)
    return state


# --------------------------------------------------
# STEPS
# --------------------------------------------------

MIN_KEEP_RATIO = 0.6
MIN_OLD_FOR_CHECK = 30
MIGRATION_MIN_NEW = 200  # stock_verified wali pehli file ke liye kam az kam itne products
SCRAPER_FILTER = []

LIMIT_MARKERS = (
    "safety limit reached",
    "reached product inspection limit",
    "results may be partial",
    "stopping collection scan to limit",
)


def selected_scrapers():
    if not SCRAPER_FILTER:
        return PRODUCT_SCRAPERS

    wanted = [w.lower() for w in SCRAPER_FILTER]

    return [
        cfg for cfg in PRODUCT_SCRAPERS
        if any(
            w in cfg["label"].lower() or w in cfg["script"].lower()
            for w in wanted
        )
    ]


LOGS_DIR = BASE_DIR / "logs"
CURRENT_RUN = {"id": "manual"}
PRODUCTS_STATE_FILE = BASE_DIR / "products_state.json"
REMOVE_AFTER_MISSING_RUNS = 2
REMOVED_KEEP_DAYS = 30
MAX_LOG_FILES = 300


def cleanup_logs():
    try:
        files = sorted(LOGS_DIR.glob("*.log"), key=lambda f: f.stat().st_mtime)
        for old in files[:-MAX_LOG_FILES]:
            old.unlink()
    except OSError:
        pass


def echo_line(script, line):
    """On GitHub Actions also print the script's output, so the live log shows progress.

    Set RUNNER_ECHO=0 to switch it off.
    """
    import os as _os

    if _os.environ.get("GITHUB_ACTIONS") != "true" or _os.environ.get("RUNNER_ECHO") == "0":
        return
    text = str(line).rstrip()
    if text:
        print(f"[{Path(script).stem}] {text}", flush=True)


ALERT_FAILED_PAGES = 3


def size_alerts(script, output):
    """Khaadi ki Sizes: {...} line dekho. Pages fail hon ya size check ruk jaye to Slack ke liye note."""
    if Path(script).name != "khaadi_scraper.py":
        return []

    import ast
    import re

    stats = None
    for line in str(output).splitlines():
        match = re.match(r"^Sizes: (\{.*\})$", line.strip())
        if match:
            try:
                parsed = ast.literal_eval(match.group(1))
            except (ValueError, SyntaxError):
                continue
            if isinstance(parsed, dict):
                stats = parsed

    if not stats:
        return []

    failed = stats.get("failed") or 0
    notes = []

    if stats.get("stopped_early"):
        notes.append(
            f"Khaadi sizes beech mein ruk gaye ({failed} pages fail), baqi products bina sizes ke hain. "
            "KHAADI_SIZE_WORKERS kam karo (4-5)."
        )
    elif isinstance(failed, int) and failed >= ALERT_FAILED_PAGES:
        notes.append(
            f"Khaadi: {failed} product pages nahi khule, un ke sizes nahi aaye. "
            "KHAADI_SIZE_WORKERS kam karo (4-5)."
        )

    return notes


def marker_alerts(output):
    """Scraper ki '[ALERT] ...' lines Slack ke liye (jaise perfume ka gender nahi mila)."""
    notes = [
        line.strip()[len("[ALERT] "):]
        for line in str(output).splitlines()
        if line.strip().startswith("[ALERT] ")
    ]
    if len(notes) > 25:
        notes = notes[:25] + [f"... aur {len(notes) - 25} alerts (log dekho)"]
    return notes


def run_script(script):
    """Script alag process mein chalao, output live log file mein likho."""
    LOGS_DIR.mkdir(exist_ok=True)
    log_path = LOGS_DIR / f"{CURRENT_RUN['id']}-{Path(script).stem}.log"

    try:
        proc = subprocess.Popen(
            [sys.executable, "-u", str(BASE_DIR / script)],
            cwd=str(BASE_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except Exception as exc:
        return False, f"Could not start {script}: {exc}", ""

    timed_out = {"value": False}

    def kill_it():
        timed_out["value"] = True
        try:
            proc.kill()
        except Exception:
            pass

    script_timeout = SCRIPT_TIMEOUTS.get(script, SCRIPT_TIMEOUT_SECONDS)
    timer = threading.Timer(script_timeout, kill_it)
    timer.start()

    lines = []
    last_state_write = 0.0

    try:
        with open(log_path, "w", encoding="utf-8") as log:
            for line in proc.stdout:
                log.write(line)
                log.flush()
                lines.append(line)
                echo_line(script, line)

                if time.time() - last_state_write > 3 and line.strip():
                    last_state_write = time.time()
                    update_state(
                        current_log=log_path.name,
                        current_line=line.strip()[-200:],
                    )

        proc.wait()
    finally:
        timer.cancel()

    output = "".join(lines)

    if timed_out["value"]:
        return False, (
            f"Timed out after {script_timeout // 60} minutes"
        ), output

    if proc.returncode == 0:
        return True, None, output

    tail = output.strip().splitlines()[-6:]
    message = " | ".join(tail) or f"Exit code {proc.returncode}"
    return False, message[-600:], output


# Jin files ke liye brand scan ne "sale khatam" confirm kiya (step_script bharta hai).
# Un ke gayab products foran removed hote hain aur 50% sanity rule un par nahi lagta.
_SALE_ENDED_FILES = set()


def track_products(outputs):
    """Sirf successful run ke baad: first_seen / last_seen / removed track karo."""
    now = utc_now()
    now_iso = now.isoformat()

    data = read_json(PRODUCTS_STATE_FILE, {})
    items = data.get("products") if isinstance(data, dict) else None

    if not isinstance(items, dict):
        items = {}

    summary = {"new": 0, "removed": 0, "returned": 0, "skipped_files": [], "big_drops": []}

    for name in outputs:
        raw = read_json(BASE_DIR / name, None)
        plist = raw if isinstance(raw, list) else (
            raw.get("products") if isinstance(raw, dict) else None
        )

        if not isinstance(plist, list):
            continue

        seen = set()

        for product in plist:
            url = product.get("product_url")
            brand = product.get("brand")

            if not url or not brand:
                continue

            key = f"{brand}|{url}"
            seen.add(key)
            entry = items.get(key)

            snapshot = {
                "brand": brand,
                "title": product.get("title"),
                "product_url": url,
                "image_url": product.get("image_url"),
                "price": product.get("price"),
                "original_price": product.get("original_price"),
                "discount_percentage": product.get("discount_percentage"),
                "source_file": name,
            }

            if entry is None:
                items[key] = {
                    **snapshot,
                    "first_seen": now_iso,
                    "last_seen": now_iso,
                    "missing_runs": 0,
                    "status": "active",
                }
                summary["new"] += 1
            else:
                if entry.get("status") == "removed":
                    summary["returned"] += 1
                    entry["returned_at"] = now_iso
                    entry.pop("removed_at", None)

                entry.update(snapshot)
                entry["last_seen"] = now_iso
                entry["missing_runs"] = 0
                entry["status"] = "active"

        active_keys = [
            k for k, e in items.items()
            if e.get("source_file") == name and e.get("status") == "active"
        ]
        missing = [k for k in active_keys if k not in seen]

        # Sanity: agar achanak aadhe se zyada gayab, to ye scraper ki galti hogi.
        sale_ended = name in _SALE_ENDED_FILES
        if sale_ended and missing:
            print(
                f"[runner]   {name}: sale khatam (brand scan), "
                f"{len(missing)} gayab products foran removed",
                flush=True,
            )
        # track_products sirf tab chalta hai jab scraper ka run poora "ok" raha (partial/failed nahi).
        # Is liye bada drop asli maana jata hai. Sirf khali file (0 products) par kuch remove nahi karte.
        if not seen and not sale_ended:
            summary["skipped_files"].append(name)
            continue
        big_drop = len(active_keys) >= 10 and len(seen) < len(active_keys) * 0.5
        if big_drop:
            print(f"[runner]   {name}: bada drop {len(active_keys)} -> {len(seen)}, scraper ok tha, manzoor", flush=True)
            summary["big_drops"].append(f"{name}: {len(active_keys)} -> {len(seen)} products (bada drop, scraper ok tha, purane hata diye). Galat lage to check karo")

        for key in missing:
            entry = items[key]
            entry["missing_runs"] = int(entry.get("missing_runs") or 0) + 1

            if entry["missing_runs"] >= (1 if (sale_ended or big_drop) else REMOVE_AFTER_MISSING_RUNS):
                entry["status"] = "removed"
                entry["removed_at"] = now_iso
                summary["removed"] += 1

    # purane removed entries 30 din baad saaf
    cutoff = now - timedelta(days=REMOVED_KEEP_DAYS)

    for key in list(items):
        entry = items[key]

        if entry.get("status") == "removed":
            removed_at = parse_iso(entry.get("removed_at"))

            if removed_at and removed_at < cutoff:
                del items[key]

    write_json(PRODUCTS_STATE_FILE, {
        "updated_at": now_iso,
        "products": items,
    })

    return summary


def keep_in_stock_only(raw):
    """Purane backup mein se sirf in-stock products rakho (sab sizes sold-out wale hata do)."""
    import json as _json

    try:
        data = _json.loads(raw.decode("utf-8"))
    except Exception:
        return raw

    def in_stock(product):
        sizes = product.get("sizes") if isinstance(product, dict) else None
        if not isinstance(sizes, list) or not sizes:
            return True  # sizes ka data nahi to chhedo mat
        return any(isinstance(x, dict) and x.get("available") for x in sizes)

    if isinstance(data, list):
        data = [item for item in data if in_stock(item)]
    elif isinstance(data, dict) and isinstance(data.get("products"), list):
        data["products"] = [item for item in data["products"] if in_stock(item)]
        if "total_products" in data:
            data["total_products"] = len(data["products"])
    else:
        return raw

    return _json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")


# Brand sale-link scan ka natija (sirf is run ka): brand ka naam -> status. step_brands bharta hai.
BRAND_SCAN_STATUS = {}


def _brand_key(name):
    import re as _re

    return _re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def brands_all_no_sale(raw):
    """True sirf tab jab file ke SAARE brands ko is run ke brand scan ne no_sale_detected kaha."""
    import json as _json

    if not raw or not BRAND_SCAN_STATUS:
        return False

    try:
        data = _json.loads(raw.decode("utf-8"))
    except Exception:
        return False

    if isinstance(data, dict):
        data = data.get("products")

    if not isinstance(data, list):
        return False

    names = {
        _brand_key(item.get("brand"))
        for item in data
        if isinstance(item, dict) and item.get("brand")
    }

    return bool(names) and all(
        BRAND_SCAN_STATUS.get(key) == "no_sale_detected" for key in names
    )


def step_script(step_id, label, script, outputs):
    started = time.time()

    # Purani files ka backup: bura naya data aaye to wapas laga denge.
    backups = {}
    for name in outputs:
        path = BASE_DIR / name
        try:
            backups[name] = path.read_bytes() if path.exists() else None
        except OSError:
            backups[name] = None

    old_counts = {name: count_products(name) for name in outputs}
    old_verified = {
        name: backups[name] is not None and stock_verified_raw(backups[name])
        for name in outputs
    }
    before = {name: file_mtime(name) for name in outputs}

    ok, error, output = run_script(script)

    lowered = output.lower()
    warnings = [m for m in LIMIT_MARKERS if m in lowered]
    alerts = size_alerts(script, output) + marker_alerts(output)

    updated = False
    rejected = []

    for name in outputs:
        after = file_mtime(name)

        if after is not None and (
            before[name] is None or after > before[name]
        ):
            updated = True

            new_count = count_products(name)
            old_count = old_counts[name]

            # Pehli baar stock-check wali file aayi: count kam hona jaiz hai.
            migrating = (
                new_count is not None
                and new_count >= MIGRATION_MIN_NEW
                and stock_verified_raw((BASE_DIR / name).read_bytes())
                and not old_verified[name]
            )

            # Brand scan ne is file ke saare brands ke liye "sale khatam" kaha aur script theek chali:
            # products ka kam hona asli hai, purana data wapas mat lagao.
            sale_ended = bool(
                ok
                and new_count is not None
                and brands_all_no_sale(backups[name])
            )
            if sale_ended:
                _SALE_ENDED_FILES.add(name)
            else:
                _SALE_ENDED_FILES.discard(name)
            if sale_ended and old_count and new_count < old_count * MIN_KEEP_RATIO:
                print(
                    f"[runner]   {name}: sale khatam (brand scan), "
                    f"{old_count} -> {new_count} manzoor",
                    flush=True,
                )

            from verify_missing import merge_verified

            if ok and new_count is not None and backups[name] is not None \
                    and merge_verified(backups[name], BASE_DIR / name):
                _SALE_ENDED_FILES.add(name)  # verify ho gaya: foran hatao
                continue

            if (
                old_count
                and not migrating
                and not sale_ended
                and old_count >= MIN_OLD_FOR_CHECK
                and (new_count is None or new_count < old_count * MIN_KEEP_RATIO)
            ):
                if backups[name] is not None:
                    (BASE_DIR / name).write_bytes(keep_in_stock_only(backups[name]))
                rejected.append(f"{name}: {old_count} -> {new_count}")

    if rejected:
        status = "rejected_drop"
        error = (
            "Naye products bohat kam aaye, purana data wapas laga diya: "
            + "; ".join(rejected)
        )
    elif not ok:
        status = "failed"
    elif not updated:
        status = "no_update"
        error = "Script finished but its output file was not updated"
    elif warnings:
        status = "partial"
        error = "Scraper hadd (limit) par ruk gaya, results adhure ho sakte hain"
    else:
        status = "ok"
        error = None

    tracking = None

    bad_files = [r.split(":")[0] for r in rejected]
    if step_id != "catalog":
        try:
            if ok and not warnings and status in ("ok", "rejected_drop"):
                names = [n for n in outputs if n not in bad_files]
            else:  # adhoora run: sirf woh files jin ke products check ho chuke
                names = [n for n in outputs if n in _SALE_ENDED_FILES]
            tracking = track_products(names)
            for _d in tracking.get("big_drops", []):
                alerts.append(_d)
            for _f in tracking.get("skipped_files", []):
                alerts.append(f"{_f}: 0 products mile, kuch remove nahi kiya")
        except Exception as exc:
            tracking = {"error": str(exc)[:200]}

    return {
        "step": step_id,
        "label": label,
        "status": status,
        "tracking": tracking,
        "rejected_files": bad_files,
        "duration_seconds": round(time.time() - started),
        "old_counts": old_counts,
        "products": {name: count_products(name) for name in outputs},
        "warnings": warnings,
        "alerts": alerts,
        "error": error,
    }


def step_brands():
    started = time.time()

    try:
        output = scan_all_brands()
    except Exception as exc:
        return {
            "step": "brands",
            "label": "Brand sale-link scan",
            "status": "failed",
            "duration_seconds": round(time.time() - started),
            "error": f"{type(exc).__name__}: {exc}"[:500],
        }

    brands = output.get("brands", []) if isinstance(output, dict) else []

    BRAND_SCAN_STATUS.clear()
    for item in brands:
        if isinstance(item, dict) and item.get("brand_name"):
            BRAND_SCAN_STATUS[_brand_key(item.get("brand_name"))] = item.get("status")

    failed = [
        {
            "brand": item.get("brand_name"),
            "error": str(item.get("error") or "")[:300],
        }
        for item in brands
        if item.get("status") == "check_failed"
    ]

    if not brands or len(failed) == len(brands):
        status = "failed"
    elif failed:
        status = "partial"
    else:
        status = "ok"

    return {
        "step": "brands",
        "label": "Brand sale-link scan",
        "status": status,
        "duration_seconds": round(time.time() - started),
        "summary": {
            "total": len(brands),
            "sale_detected": sum(
                1 for b in brands if b.get("status") == "sale_detected"
            ),
            "no_sale_detected": sum(
                1 for b in brands if b.get("status") == "no_sale_detected"
            ),
            "failed": len(failed),
        },
        "failed_brands": failed,
        "error": None,
    }


# --------------------------------------------------
# ONE FULL RUN
# --------------------------------------------------

def execute_run(selected, schedule_next):
    started_dt = utc_now()

    run = {
        "run_id": started_dt.strftime("%Y%m%d-%H%M%S"),
        "started_at": started_dt.isoformat(),
        "finished_at": None,
        "duration_seconds": None,
        "overall": "running",
        "steps": [],
    }

    CURRENT_RUN["id"] = run["run_id"]
    cleanup_logs()

    update_state(
        running=True,
        current_step="starting",
        current_run_started_at=run["started_at"],
    )

    plan = []

    if "brands" in selected:
        plan.append(("Brand sale-link scan", step_brands))

    if "products" in selected:
        for cfg in selected_scrapers():
            plan.append((
                f"Scraper: {cfg['label']}",
                lambda cfg=cfg: step_script(
                    cfg["script"],
                    cfg["label"],
                    cfg["script"],
                    cfg["outputs"],
                ),
            ))

    if "catalog" in selected:
        plan.append((
            "Build catalog",
            lambda: step_script(
                "catalog",
                "Build sale_products.json",
                "build_catalog.py",
                ["sale_products.json"],
            ),
        ))

    for index, (label, func) in enumerate(plan):
        update_state(
            current_step=label,
            steps_done=index,
            steps_total=len(plan),
        )

        print(f"[runner] STEP {index + 1}/{len(plan)}: {label}", flush=True)

        try:
            result = func()
        except Exception:
            result = {
                "step": label,
                "label": label,
                "status": "failed",
                "duration_seconds": 0,
                "error": traceback.format_exc()[-500:],
            }

        run["steps"].append(result)

        print(
            f"[runner]   -> {result['status']} "
            f"({result.get('duration_seconds')}s)",
            flush=True,
        )

        if result.get("error"):
            print(f"[runner]   error: {result['error'][:200]}", flush=True)

        next_is_scraper = (
            index + 1 < len(plan)
            and plan[index + 1][0].startswith("Scraper:")
        )

        if label.startswith("Scraper:") and next_is_scraper:
            time.sleep(PAUSE_BETWEEN_SCRAPERS_SECONDS)

    statuses = [step["status"] for step in run["steps"]]

    if statuses and all(s == "ok" for s in statuses):
        overall = "ok"
    elif statuses and all(s == "failed" for s in statuses):
        overall = "failed"
    else:
        overall = "partial"

    finished_dt = utc_now()
    run["finished_at"] = finished_dt.isoformat()
    run["duration_seconds"] = round(
        (finished_dt - started_dt).total_seconds()
    )
    run["overall"] = overall

    history = read_json(HISTORY_FILE, [])

    if not isinstance(history, list):
        history = []

    write_json(HISTORY_FILE, ([run] + history)[:MAX_HISTORY_RUNS])

    fields = {
        "running": False,
        "current_step": None,
        "current_log": None,
        "current_line": None,
        "steps_done": len(plan),
        "steps_total": len(plan),
        "last_run_id": run["run_id"],
        "last_run_at": run["finished_at"],
        "last_run_overall": overall,
    }

    if schedule_next:
        fields["interval_hours"] = INTERVAL_HOURS
        fields["next_run_at"] = (
            finished_dt + timedelta(hours=INTERVAL_HOURS)
        ).isoformat()

    update_state(**fields)

    print(
        f"[runner] Run finished: {overall} in "
        f"{run['duration_seconds']}s",
        flush=True,
    )

    return run


# --------------------------------------------------
# LOOP
# --------------------------------------------------

def wait_until(target):
    while True:
        remaining = (target - utc_now()).total_seconds()

        if remaining <= 0:
            return

        update_state(heartbeat_at=utc_now().isoformat(), running=False)
        time.sleep(min(60, remaining))


def main():
    parser = argparse.ArgumentParser(description="SaleRadar runner")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--only", default="")
    parser.add_argument("--scraper", default="")
    args = parser.parse_args()
    SCRAPER_FILTER[:] = [x.strip() for x in args.scraper.split(",") if x.strip()]

    if args.only:
        selected = {part.strip() for part in args.only.split(",") if part.strip()}
    else:
        selected = set(VALID_STEPS)

    unknown = selected - VALID_STEPS

    if unknown:
        parser.error(
            f"Unknown step(s): {', '.join(sorted(unknown))}. "
            f"Valid: {', '.join(sorted(VALID_STEPS))}"
        )

    if args.once:
        use_db = os.environ.get("DB_SYNC") == "1"
        if use_db:
            import db_sync
            db_sync.restore_from_db()
        execute_run(selected, schedule_next=False)
        if use_db:
            db_sync.sync_to_db()
        return

    print(
        f"[runner] SaleRadar runner started. "
        f"Interval: every {INTERVAL_HOURS} hours.",
        flush=True,
    )

    update_state(
        running=False,
        current_step=None,
        interval_hours=INTERVAL_HOURS,
        runner_started_at=utc_now().isoformat(),
        runner_pid=os.getpid(),
    )

    try:
        while True:
            state = read_json(STATE_FILE, {})
            next_run = parse_iso(
                state.get("next_run_at") if isinstance(state, dict) else None
            )

            if next_run and next_run > utc_now():
                print(f"[runner] Waiting until {next_run.isoformat()}", flush=True)
                wait_until(next_run)

            execute_run(selected, schedule_next=True)

            if os.environ.get("DB_SYNC") == "1":
                try:
                    import db_sync
                    db_sync.sync_to_db()
                except Exception as exc:
                    print(f"[runner] DB sync fail: {exc}", flush=True)

    except KeyboardInterrupt:
        update_state(running=False, current_step=None)
        print("\n[runner] Stopped.", flush=True)


if __name__ == "__main__":
    main()
