"""
The EVALUATION benchmark — the number that proves the system works.

We built a labeled test set (data/eval_set.csv): devices we KNOW were recalled
("recalled") and devices that clearly were not ("clear"). We run the system's
decision core on each and check whether it got the right answer, then report
precision / recall / accuracy and a confusion matrix.

This evaluates the deterministic retrieval + matching + decision core (fast and
reproducible) — the part that actually determines each verdict.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import config
from src.agents.crew import _finalize, _match_strength
from src.rag.vector_store import search

EVAL_FILE = config.DATA_DIR / "eval_set.csv"


def quick_state(device: dict[str, str]) -> dict[str, Any]:
    """Fast, LLM-free analysis: RAG search -> match-check -> finalize. Full state."""
    seen: dict[str, dict] = {}
    queries = [
        f"{device['manufacturer']} {device['device_name']}",
        device["device_name"],
        device.get("model", ""),
    ]
    for q in queries:
        if not q:
            continue
        for rec in search(q, limit=5):
            key = rec.get("recall_number") or rec.get("product", "")[:40]
            if key not in seen or rec["score"] > seen[key]["score"]:
                seen[key] = rec

    rank = {"verified": 0, "weak": 1, "unrelated": 2}
    for rec in seen.values():
        rec["match"] = _match_strength(device, rec)
    evidence = sorted(seen.values(), key=lambda r: (rank[r["match"]], -r["score"]))[:6]

    state = {"device": device, "evidence": evidence}
    _finalize(state)
    return state


def quick_verdict(device: dict[str, str]) -> dict[str, Any]:
    """Fast, LLM-free verdict (just the decision)."""
    return quick_state(device)["decision"]


def run_benchmark() -> dict[str, Any]:
    """Run the system over the labeled set and compute metrics."""
    with open(EVAL_FILE, newline="", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))

    tp = fp = tn = fn = 0
    rows = []
    for case in cases:
        decision = quick_verdict(case)
        # "flagged" = the system raised a concern (ALERT or Monitor).
        flagged = decision["action"] != "No action"
        should_flag = case["expected"] == "recalled"

        if should_flag and flagged:
            outcome, tp = "correct (caught)", tp + 1
        elif should_flag and not flagged:
            outcome, fn = "MISS (false negative)", fn + 1
        elif not should_flag and flagged:
            outcome, fp = "FALSE ALARM", fp + 1
        else:
            outcome, tn = "correct (clear)", tn + 1

        rows.append({
            "device": f"{case['device_name']} ({case['manufacturer']})",
            "expected": case["expected"],
            "action": decision["action"],
            "outcome": outcome,
        })

    total = tp + fp + tn + fn
    accuracy = (tp + tn) / total if total else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    return {
        "accuracy": round(accuracy, 3),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "confusion": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "n": total,
        "rows": rows,
    }


if __name__ == "__main__":
    m = run_benchmark()
    print(f"Cases: {m['n']}")
    print(f"Accuracy : {m['accuracy']:.0%}")
    print(f"Precision: {m['precision']:.0%}   (of flagged, how many were truly recalled)")
    print(f"Recall   : {m['recall']:.0%}   (of recalled, how many we caught)")
    print(f"F1       : {m['f1']:.0%}")
    print(f"Confusion: {m['confusion']}")
    print("\nPer-case:")
    for r in m["rows"]:
        print(f"  {r['outcome']:22} | {r['device']:40} | -> {r['action']}")
