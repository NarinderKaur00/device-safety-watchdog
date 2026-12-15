"""
Run the AI agent crew on the hospital inventory and print a safety report.

Usage:
    python scripts/run_investigation.py            # investigate ALL devices
    python scripts/run_investigation.py DEV-001    # investigate one device

Needs: Ollama running + llama3.2:3b pulled, and the Phase 2 index built.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src.agents.llm import health_check
from src.agents.crew import investigate


def load_inventory() -> list[dict[str, str]]:
    with open(config.INVENTORY_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    if not health_check():
        print("❌ Ollama is not reachable or the model isn't pulled.")
        print(f"   Start the Ollama app and run:  ollama pull {config.LLM_MODEL}")
        sys.exit(1)

    inventory = load_inventory()
    wanted = sys.argv[1] if len(sys.argv) > 1 else None
    if wanted:
        inventory = [d for d in inventory if d["device_id"] == wanted]
        if not inventory:
            print(f"No device with id {wanted}")
            sys.exit(1)

    for device in inventory:
        print("\n" + "=" * 70)
        print(f"Investigating: {device['device_name']} ({device['manufacturer']})")
        print("=" * 70)
        state = investigate(device, verbose=True)

        d = state["decision"]
        flag = "*** ALERT ***" if d["alert"] else "OK"
        print(f"\n  RESULT: {flag}  |  Action: {d['action']}  |  "
              f"Risk: {state['risk']['level']}")
        print(f"  Why: {d['justification']}")
        if d["citations"]:
            print(f"  Evidence (FDA recall numbers): {', '.join(d['citations'])}")
        print(f"  (agent steps: {len(state['trace'])}, revisions: {state['revisions']})")


if __name__ == "__main__":
    main()
