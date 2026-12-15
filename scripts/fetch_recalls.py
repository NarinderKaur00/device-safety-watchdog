"""
Phase 1 script: pull REAL FDA recall data for the hospital's inventory.

What it does:
  1. Reads the hospital's device list (data/sample_inventory.csv).
  2. For each device, searches the FDA recall database by manufacturer AND by
     device name.
  3. Saves everything it finds to data/recalls.json.

Run it with:  python scripts/fetch_recalls.py
(Run from the project root so the imports resolve.)
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

# Make the project root importable when run as `python scripts/fetch_recalls.py`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src.data.openfda import search_recalls


def load_inventory() -> list[dict[str, str]]:
    with open(config.INVENTORY_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    inventory = load_inventory()
    print(f"Loaded {len(inventory)} devices from the hospital inventory.\n")

    all_recalls: dict[str, dict] = {}  # keyed by recall_number to de-duplicate

    for item in inventory:
        name = item["device_name"]
        maker = item["manufacturer"]
        print(f"Checking FDA recalls for: {name} ({maker}) ...")

        found = 0
        # Search by manufacturer and by device name; combine the results.
        for term, field in [(maker, "recalling_firm"), (name, "product_description")]:
            for rec in search_recalls(term, field=field, limit=50):
                key = rec["recall_number"] or f"{rec['firm']}|{rec['product'][:40]}"
                if key not in all_recalls:
                    rec["matched_device_id"] = item["device_id"]
                    rec["matched_device_name"] = name
                    all_recalls[key] = rec
                    found += 1
        print(f"    -> {found} new recall record(s)")

    recalls = list(all_recalls.values())
    config.DATA_DIR.mkdir(exist_ok=True)
    with open(config.RECALLS_FILE, "w", encoding="utf-8") as f:
        json.dump(recalls, f, indent=2)

    print(f"\nSaved {len(recalls)} unique recall records to {config.RECALLS_FILE}")
    # Show a small preview so you can see real data came back.
    print("\nPreview:")
    for rec in recalls[:5]:
        print(f"  [{rec['classification'] or '?'}] {rec['product'][:60]}  ({rec['firm']})")


if __name__ == "__main__":
    main()
