"""
Stress test — deliberately hard cases to find where the system FAILS.

We feed devices whose ground truth we know (famous real recalls, and obviously-
clear items) and look for mistakes: MISSES (recalled but not flagged) and FALSE
ALARMS (clear but flagged). This is how we find the system's real limits.

Run (with the API stopped, so the vector DB is free):
    python scripts/find_failures.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.eval.benchmark import quick_verdict

# (device_name, manufacturer, model, expected, why)
CASES = [
    # --- Real, well-known recalls the system SHOULD catch ---
    ("Ventilator", "Philips Respironics", "DreamStation", "recalled", "famous real CPAP/ventilator recall"),
    ("Infusion Pump", "Baxter", "Sigma Spectrum", "recalled", "real; in our corpus"),
    ("Insulin Pump", "Medtronic", "MiniMed", "recalled", "real"),
    ("Pacemaker", "Abbott", "Assurity", "recalled", "real battery/firmware recalls"),

    # --- Real recalls in categories our corpus barely covers (likely MISSES) ---
    ("Hip Implant", "Stryker", "LFIT V40", "recalled", "real recall; 'hip' sparse in corpus"),
    ("Knee Implant", "Exactech", "Optetrak", "recalled", "huge real recall; 'knee' not fetched"),
    ("IVC Filter", "Cook Medical", "Celect", "recalled", "real recall; category likely absent"),

    # --- Clear items that might trigger FALSE ALARMS ---
    ("Coffee Machine", "Baxter", "CM-100", "clear", "maker matches, absurd device type"),
    ("Stethoscope", "Medtronic", "S1", "clear", "maker matches, type mismatch"),
    ("Office Chair", "Stryker", "CH-9", "clear", "maker matches, non-medical"),
    ("Hospital Bed", "GenericBedCo", "B1", "clear", "generic word 'bed'"),
    ("Thermometer", "AcmeMedical", "T1", "clear", "clearly clear"),
]


def main() -> None:
    misses, false_alarms = [], []
    print(f"{'result':6} | {'expected':9} | {'action':26} | device")
    print("-" * 90)
    for name, maker, model, expected, why in CASES:
        action = quick_verdict({"device_name": name, "manufacturer": maker, "model": model})["action"]
        flagged = action != "No action"
        should = expected == "recalled"
        ok = flagged == should
        tag = "PASS" if ok else "FAIL"
        if not ok and should:
            misses.append((name, maker, why))
        if not ok and not should:
            false_alarms.append((name, maker, why))
        print(f"{tag:6} | {expected:9} | {action:26} | {name} by {maker}  ({why})")

    print("\n" + "=" * 70)
    print(f"MISSES (recalled but NOT flagged): {len(misses)}")
    for n, m, w in misses:
        print(f"  - {n} by {m}  — {w}")
    print(f"FALSE ALARMS (clear but flagged): {len(false_alarms)}")
    for n, m, w in false_alarms:
        print(f"  - {n} by {m}  — {w}")


if __name__ == "__main__":
    main()
