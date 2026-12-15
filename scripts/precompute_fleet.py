"""
Precompute the fast (LLM-free) safety verdict for EVERY device, saved to
data/fleet_status.json. The Overview page then loads this instantly instead of
scanning all devices on every visit.

Run (with the dashboard NOT running, to avoid the DB lock):
    python scripts/precompute_fleet.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src import db
from src.eval.benchmark import quick_state


def main() -> None:
    with open(config.INVENTORY_FILE, newline="", encoding="utf-8") as f:
        inventory = list(csv.DictReader(f))

    print(f"Scanning {len(inventory)} devices against the recall index...")
    out: dict[str, dict] = {}
    for i, device in enumerate(inventory, 1):
        state = quick_state(device)
        out[device["device_id"]] = state["decision"]
        db.save_verdict(device["device_id"], state["decision"], state["risk"], user="system")
        if i % 10 == 0 or i == len(inventory):
            print(f"  {i}/{len(inventory)} done", flush=True)

    with open(config.FLEET_STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=str)
    db.log_action("system", "fleet_scan", f"{len(inventory)} devices")

    alerts = sum(1 for v in out.values() if v.get("alert"))
    monitor = sum(1 for v in out.values() if v.get("action") == "Monitor")
    clear = len(out) - alerts - monitor
    print(f"\nSaved {len(out)} verdicts to {config.FLEET_STATUS_FILE}")
    print(f"  ALERT: {alerts}  |  Monitor: {monitor}  |  Clear: {clear}")


if __name__ == "__main__":
    main()
