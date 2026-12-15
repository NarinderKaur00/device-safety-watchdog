"""
Build the hospital inventory from REAL FDA-registered devices (GUDID).

Instead of a hand-made list, this pulls real registered medical devices from the
FDA's GUDID database (openFDA device/udi) — real manufacturers, real model
numbers, real device types — for common hospital device categories.

Run:  python scripts/build_inventory_gudid.py
"""
from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src import db

random.seed(7)
UDI_ENDPOINT = "https://api.fda.gov/device/udi.json"

# (GMDN search term, clean display name, department) — common hospital categories.
CATEGORIES = [
    ("infusion pump", "Infusion Pump", "ICU"),
    ("ventilator", "Ventilator", "ICU"),
    ("defibrillator", "Defibrillator", "Emergency"),
    ("patient monitor", "Patient Monitor", "ICU"),
    ("insulin pump", "Insulin Pump", "Endocrinology"),
    ("pacemaker", "Pacemaker", "Cardiology"),
    ("surgical stapler", "Surgical Stapler", "Operating Theatre"),
    ("endoscope", "Endoscope", "Gastroenterology"),
    ("ultrasound", "Ultrasound System", "Radiology"),
    ("catheter", "Catheter", "Cardiology"),
    ("hemodialysis", "Dialysis Machine", "Dialysis Unit"),
    ("pulse oximeter", "Pulse Oximeter", "ICU"),
    ("infant incubator", "Infant Incubator", "NICU"),
    ("surgical drill", "Surgical Drill", "Operating Theatre"),
    ("hip joint", "Hip Implant", "Orthopaedics"),
    ("knee joint", "Knee Implant", "Orthopaedics"),
    ("electrocardiograph", "ECG Machine", "Cardiology"),
    ("syringe pump", "Syringe Pump", "ICU"),
    ("bronchoscope", "Bronchoscope", "Pulmonology"),
    ("surgical saw", "Surgical Saw", "Operating Theatre"),
]


def fetch(term: str, limit: int = 20) -> list[dict]:
    params = {"search": f'gmdn_terms.name:"{term}"', "limit": limit}
    if config.OPENFDA_API_KEY:
        params["api_key"] = config.OPENFDA_API_KEY
    try:
        r = requests.get(UDI_ENDPOINT, params=params, timeout=30)
        if r.status_code == 404:
            return []
        r.raise_for_status()
        return r.json().get("results", [])
    except requests.RequestException:
        return []


def clean_company(c: str) -> str:
    c = (c or "").strip().title()
    for suf in (", Inc.", ", Inc", ", Corp.", ", Corporation", ", Llc", ", Ltd.",
                ", Ltd", ", Co.", ", L.P.", ", N.V."):
        if c.endswith(suf):
            c = c[: -len(suf)]
    return c.strip(" .,")


def main() -> None:
    rows: list[dict] = []
    seen: set = set()
    n = 1
    for term, name, dept in CATEGORIES:
        got = 0
        for rec in fetch(term):
            company = clean_company(rec.get("company_name", ""))
            brand = (rec.get("brand_name") or "").strip()
            version = (rec.get("version_or_model_number") or "").strip()
            model = brand if brand and brand.upper() != "N/A" else version
            if not company or not model:
                continue
            key = (company.lower(), name.lower(), model.lower())
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "device_id": f"DEV-{n:03d}", "device_name": name,
                "manufacturer": company, "model": model[:40],
                "department": dept, "quantity": random.randint(1, 30),
            })
            n += 1
            got += 1
            if got >= 7:
                break
        print(f"  {name}: {got} real devices")

    with open(config.INVENTORY_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["device_id", "device_name", "manufacturer",
                                          "model", "department", "quantity"])
        w.writeheader()
        w.writerows(rows)
    print(f"\nWrote {len(rows)} REAL FDA-registered devices to {config.INVENTORY_FILE}")

    with db.get_conn() as c:
        for tbl in ("devices", "verdicts", "remediation", "notifications"):
            c.execute(f"DELETE FROM {tbl}")
    db.import_devices_from_csv()
    if config.FLEET_STATUS_FILE.exists():
        config.FLEET_STATUS_FILE.unlink()
    print("Reset DB inventory + reimported real devices.")


if __name__ == "__main__":
    main()
