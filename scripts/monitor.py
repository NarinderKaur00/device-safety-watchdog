"""
Scheduled auto-monitoring — re-checks every device and alerts on NEW dangers.

Run on a schedule (Windows Task Scheduler / cron):
    python scripts/monitor.py              # rescan + notify on new alerts
    python scripts/monitor.py --refresh    # also re-download FDA recalls first
    python scripts/monitor.py --demo       # inject a demo notification (to see the UI)

What it does:
  1. (optional) re-downloads FDA recalls and rebuilds the search index.
  2. Re-checks every device.
  3. If a device is newly dangerous (wasn't an alert before, is now), it creates
     an in-app notification + audit entry, and optionally emails the team.

Email is sent only if SMTP_* environment variables are set (otherwise skipped) —
so it works out of the box with in-app notifications and no credentials.
"""
from __future__ import annotations

import os
import smtplib
import sys
from email.mime.text import MIMEText
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import db
from src.eval.benchmark import quick_state


def _send_email(subject: str, body: str) -> bool:
    host = os.environ.get("SMTP_HOST")
    to = os.environ.get("ALERT_TO")
    if not host or not to:
        return False  # not configured -> skip quietly
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = os.environ.get("SMTP_USER", "watchdog@localhost")
    msg["To"] = to
    try:
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587"))) as s:
            s.starttls()
            if os.environ.get("SMTP_USER"):
                s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASS", ""))
            s.send_message(msg)
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"  email failed: {exc}")
        return False


def run_monitor(refresh: bool = False) -> list[str]:
    if refresh:
        print("Refreshing FDA recall data and rebuilding the index...")
        from scripts.fetch_recalls import main as fetch_main
        from src.rag.vector_store import build_index
        fetch_main()
        build_index(reset=True)

    inventory = db.list_devices()
    previous = db.fleet_latest()   # verdicts BEFORE this run
    new_alerts: list[str] = []

    print(f"Monitoring {len(inventory)} devices...")
    for d in inventory:
        state = quick_state(d)
        decision = state["decision"]
        old = previous.get(d["device_id"], {})
        db.save_verdict(d["device_id"], decision, state["risk"], "monitor")

        if decision["alert"] and not old.get("alert"):
            msg = (f"NEW ALERT: {d['device_name']} ({d['manufacturer']}) — "
                   f"{decision['action']} [{', '.join(decision['citations']) or 'no cite'}]")
            db.add_notification(d["device_id"], msg, "alert")
            new_alerts.append(msg)

    db.log_action("monitor", "scheduled_scan", f"{len(new_alerts)} new alert(s)")
    if new_alerts:
        body = "New medical-device safety alerts:\n\n" + "\n".join(new_alerts)
        if _send_email(f"[Watchdog] {len(new_alerts)} new device alert(s)", body):
            print("  emailed the team.")
    return new_alerts


def main() -> None:
    if "--demo" in sys.argv:
        db.add_notification("DEV-001",
                            "DEMO: New Class I FDA recall detected affecting a monitored device.",
                            "alert")
        print("Demo notification added — check the dashboard Overview.")
        return

    alerts = run_monitor(refresh="--refresh" in sys.argv)
    print(f"\nDone. {len(alerts)} new alert(s).")
    for a in alerts[:10]:
        print("  -", a)


if __name__ == "__main__":
    main()
