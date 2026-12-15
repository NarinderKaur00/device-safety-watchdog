"""
Generate a realistic hospital inventory (~120 devices) into data/sample_inventory.csv.

Real hospitals buy mostly from a handful of big manufacturers, so we build the
inventory from real vendors and the device types they actually make. We weight
toward the vendors we have FDA recall data for (so matches are meaningful), plus
a few others for variety (those will usually come back "clear").

Run:  python scripts/generate_inventory.py
"""
from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config

random.seed(42)

# manufacturer -> list of (device_type, [models])
CATALOG: dict[str, list[tuple[str, list[str]]]] = {
    "Stryker": [
        ("Surgical Drill", ["CORE 2", "System 8", "RemB"]),
        ("Cranial Drill", ["Elite"]),
        ("Hip Implant", ["Accolade II", "Trident II", "LFIT V40"]),
        ("Knee Implant", ["Triathlon", "Scorpio NRG"]),
        ("Bone Cement", ["Simplex P", "Simplex HV"]),
        ("Surgical Saw", ["System 7 Sagittal", "System 8 Oscillating"]),
        ("Surgical Navigation System", ["NAV3i"]),
        ("Endoscopic Camera", ["1688 AIM", "1588 AIM"]),
        ("Smoke Evacuator", ["PlumePort"]),
        ("Hospital Bed", ["InTouch", "SV2"]),
        ("Patient Stretcher", ["Prime", "Power-PRO XT"]),
    ],
    "Medtronic": [
        ("Ventilator", ["Puritan Bennett 980", "PB560"]),
        ("Insulin Pump", ["MiniMed 770G", "MiniMed 780G"]),
        ("Pacemaker", ["Azure XT", "Micra AV"]),
        ("Implantable Defibrillator", ["Cobalt XT"]),
        ("Surgical Stapler", ["Signia", "Endo GIA"]),
        ("Spinal System", ["CD Horizon Solera"]),
        ("Infusion Pump", ["SynchroMed II"]),
        ("Pulse Oximeter", ["Nellcor PM1000N"]),
        ("Deep Brain Stimulator", ["Percept PC"]),
        ("Catheter", ["Arctic Front"]),
        ("Bone Graft", ["Infuse"]),
    ],
    "Baxter": [
        ("Infusion Pump", ["Sigma Spectrum", "Spectrum IQ"]),
        ("Dialysis Machine", ["AK 98", "Artis"]),
        ("IV Administration Set", ["Clearlink"]),
        ("Syringe Pump", ["AS50"]),
        ("Blood Warmer", ["Fluido"]),
    ],
    "Philips": [
        ("Defibrillator", ["HeartStart MRx", "HeartStart FR3"]),
        ("Patient Monitor", ["IntelliVue MX550", "IntelliVue MX40"]),
        ("Ventilator", ["Trilogy Evo", "V60"]),
        ("CPAP Machine", ["DreamStation", "DreamStation 2"]),
        ("Ultrasound System", ["EPIQ Elite", "Affiniti 70"]),
        ("CT Scanner", ["Incisive CT"]),
        ("MRI Scanner", ["Ingenia 3.0T"]),
        ("X-ray System", ["DigitalDiagnost C90"]),
        ("Fetal Monitor", ["Avalon FM30"]),
        ("ECG Machine", ["PageWriter TC70"]),
    ],
    "GE Healthcare": [
        ("Patient Monitor", ["CARESCAPE B650", "CARESCAPE B450"]),
        ("Ultrasound System", ["Vivid E95", "LOGIQ E10"]),
        ("CT Scanner", ["Revolution CT"]),
        ("MRI Scanner", ["SIGNA Premier"]),
        ("X-ray System", ["Definium 656"]),
        ("Mammography System", ["Senographe Pristina"]),
        ("Anesthesia Machine", ["Aisys CS2"]),
        ("Infant Incubator", ["Giraffe OmniBed"]),
        ("Fetal Monitor", ["Corometrics 250cx"]),
        ("ECG Machine", ["MAC 2000"]),
    ],
    "Olympus": [
        ("Endoscope", ["CF-HQ190", "GIF-H190"]),
        ("Bronchoscope", ["BF-H190"]),
        ("Colonoscope", ["CF-HQ190L"]),
        ("Duodenoscope", ["TJF-Q190V"]),
        ("Ureteroscope", ["URF-V3"]),
    ],
    "Siemens Healthineers": [
        ("CT Scanner", ["SOMATOM X.cite"]),
        ("MRI Scanner", ["MAGNETOM Vida"]),
        ("X-ray System", ["Ysio Max"]),
        ("Lab Analyzer", ["Atellica"]),
    ],
    "B. Braun": [
        ("Infusion Pump", ["Infusomat Space", "Perfusor Space"]),
        ("IV Administration Set", ["Intrafix"]),
    ],
    "Zimmer Biomet": [
        ("Hip Implant", ["Taperloc", "G7"]),
        ("Knee Implant", ["Persona", "NexGen"]),
    ],
    "Abbott": [
        ("Glucose Monitor", ["FreeStyle Libre 3"]),
        ("Coronary Stent", ["Xience Skypoint"]),
    ],
    "Dräger": [
        ("Anesthesia Machine", ["Perseus A500"]),
        ("Infant Incubator", ["Isolette 8000"]),
    ],
    "Hill-Rom": [
        ("Hospital Bed", ["Progressa", "Centrella"]),
        ("Patient Stretcher", ["TranStar"]),
    ],
    "Mindray": [
        ("Patient Monitor", ["BeneVision N22"]),
        ("Ultrasound System", ["Resona 7"]),
    ],
    "Boston Scientific": [
        ("Coronary Stent", ["SYNERGY"]),
        ("Pacemaker", ["ACCOLADE"]),
        ("Ureteroscope", ["LithoVue"]),
    ],
    "Smith & Nephew": [
        ("Hip Implant", ["POLARSTEM"]),
        ("Knee Implant", ["JOURNEY II"]),
        ("Wound Dressing", ["PICO"]),
    ],
    "Fresenius": [
        ("Dialysis Machine", ["2008T", "5008S"]),
    ],
}

# device type -> department
DEPT = {
    "Surgical Drill": "Operating Theatre", "Cranial Drill": "Operating Theatre",
    "Surgical Saw": "Operating Theatre", "Surgical Stapler": "Operating Theatre",
    "Endoscopic Camera": "Operating Theatre", "Surgical Navigation System": "Operating Theatre",
    "Smoke Evacuator": "Operating Theatre",
    "Hip Implant": "Orthopaedics", "Knee Implant": "Orthopaedics",
    "Bone Cement": "Orthopaedics", "Spinal System": "Orthopaedics",
    "Bone Graft": "Orthopaedics",
    "Ventilator": "ICU", "Patient Monitor": "ICU", "Infusion Pump": "ICU",
    "Syringe Pump": "ICU", "Pulse Oximeter": "ICU", "Blood Warmer": "ICU",
    "Insulin Pump": "Endocrinology", "Glucose Monitor": "Endocrinology",
    "Pacemaker": "Cardiology", "Implantable Defibrillator": "Cardiology",
    "Coronary Stent": "Cardiology", "ECG Machine": "Cardiology",
    "Defibrillator": "Emergency",
    "Deep Brain Stimulator": "Neurology", "Catheter": "Cardiology",
    "Dialysis Machine": "Dialysis Unit", "IV Administration Set": "Wards",
    "Ultrasound System": "Radiology", "CT Scanner": "Radiology",
    "MRI Scanner": "Radiology", "X-ray System": "Radiology",
    "Mammography System": "Radiology", "Lab Analyzer": "Pathology",
    "CPAP Machine": "Respiratory", "Fetal Monitor": "Maternity",
    "Anesthesia Machine": "Anaesthesia",
    "Infant Incubator": "NICU",
    "Endoscope": "Gastroenterology", "Bronchoscope": "Pulmonology",
    "Colonoscope": "Gastroenterology", "Duodenoscope": "Gastroenterology",
    "Ureteroscope": "Urology",
    "Hospital Bed": "Wards", "Patient Stretcher": "Emergency", "Wound Dressing": "Wards",
}


def main() -> None:
    rows = []
    n = 1
    for maker, devices in CATALOG.items():
        for device_name, models in devices:
            for model in models:
                rows.append({
                    "device_id": f"DEV-{n:03d}",
                    "device_name": device_name,
                    "manufacturer": maker,
                    "model": model,
                    "department": DEPT.get(device_name, "General"),
                    "quantity": random.randint(1, 40),
                })
                n += 1

    with open(config.INVENTORY_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} devices to {config.INVENTORY_FILE}")
    makers = {r["manufacturer"] for r in rows}
    print(f"Manufacturers: {len(makers)} | Device types: "
          f"{len({r['device_name'] for r in rows})}")


if __name__ == "__main__":
    main()
