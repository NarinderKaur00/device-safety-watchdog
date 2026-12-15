"""
Report generation — produces a full written safety report.

Design: the FACTS in the report (verdict, cited recalls, ML trend) are filled in
deterministically from real data, so nothing is invented. The LLM writes only the
executive-summary narrative, from those same facts. This matches "generate a
final report" while staying grounded.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from src.agents.crew import investigate
from src.agents.llm import chat
from src.ml.early_warning import predict_device


def build_device_report(device: dict[str, str]) -> dict[str, Any]:
    """Run the full analysis for one device and return a markdown report."""
    state = investigate(device, verbose=False)
    trend = predict_device(device)

    decision = state["decision"]
    risk = state["risk"]
    evidence = state["evidence"]
    by_num = {r.get("recall_number"): r for r in evidence}

    # --- LLM writes ONLY the executive summary, from the real facts ---
    facts = (
        f"Device: {device['device_name']} by {device['manufacturer']} "
        f"(model {device.get('model', '')}).\n"
        f"Verdict: {decision['action']} (risk {risk['level']}).\n"
        f"Reason: {decision['justification']}\n"
        f"Early-warning ML trend: {trend['status']} "
        f"(score {trend['early_warning_score']}/100, recent change {trend['recent_change_pct']}%)."
    )
    try:
        summary = chat(
            "You are a hospital biomedical safety officer. Write a concise 3-4 sentence "
            "executive summary for a device safety report, using ONLY the facts given. "
            "Do not invent recalls or numbers.",
            facts,
        )
    except Exception:  # noqa: BLE001
        summary = decision["justification"]

    # --- Assemble the markdown report deterministically ---
    lines = [
        f"# Device Safety Report — {device['device_name']}",
        f"*Generated {date.today().isoformat()} · Device Safety Watchdog*",
        "",
        "## Executive summary",
        summary,
        "",
        "## Device details",
        f"- **Device:** {device['device_name']}",
        f"- **Manufacturer:** {device['manufacturer']}",
        f"- **Model:** {device.get('model', '—')}",
        f"- **Department:** {device.get('department', '—')}",
        f"- **Units in service:** {device.get('quantity', '—')}",
        "",
        "## Verdict",
        f"- **Action:** {decision['action']}",
        f"- **Risk level:** {risk['level']}",
        f"- **Basis:** {decision['justification']}",
        "",
        "## Cited FDA evidence",
    ]
    if decision["citations"]:
        for num in decision["citations"]:
            rec = by_num.get(num, {})
            lines += [
                f"### {num} — {rec.get('classification', '')} ({rec.get('status', '')})",
                f"- **Product:** {rec.get('product', '')}",
                f"- **Manufacturer:** {rec.get('firm', '')}",
                f"- **Reason:** {rec.get('reason', '')}",
                "",
            ]
    else:
        lines.append("No matching FDA recalls were cited.\n")

    lines += [
        "## ML early-warning analysis",
        f"- **Trend status:** {trend['status']}",
        f"- **Early-warning score:** {trend['early_warning_score']}/100",
        f"- **Total adverse-event reports:** {trend['total_reports']:,}",
        f"- **Recent change:** {trend['recent_change_pct']:+.0f}%",
        f"- **Anomaly months detected:** {len(trend['anomaly_months'])}",
        "",
        "## Recommended action",
        f"**{decision['action']}.** "
        + ("Remove affected units from service and verify lot/serial numbers against the cited recall(s)."
           if decision["alert"]
           else "Continue monitoring; verify model/lot numbers against any historical recalls."),
        "",
        "---",
        "*This report was generated locally from public FDA data. Verify against official "
        "FDA records before acting.*",
    ]
    report_md = "\n".join(lines)
    return {"markdown": report_md, "state": state, "trend": trend}


def build_pdf(markdown_text: str) -> bytes:
    """Render a simple markdown report (headings, bullets, text) to PDF bytes."""
    import re
    from io import BytesIO

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (ListFlowable, ListItem, Paragraph,
                                    SimpleDocTemplate, Spacer)

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm,
                            leftMargin=2 * cm, rightMargin=2 * cm)
    styles = getSampleStyleSheet()
    story: list = []
    bullets: list = []

    def clean(t: str) -> str:
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"\*(.+?)\*", r"<i>\1</i>", t)
        # PDF fonts can't render emoji — drop non-latin glyphs safely.
        return t.encode("latin-1", "ignore").decode("latin-1")

    def flush() -> None:
        nonlocal bullets
        if bullets:
            story.append(ListFlowable(
                [ListItem(Paragraph(clean(b), styles["BodyText"])) for b in bullets],
                bulletType="bullet"))
            bullets = []

    for line in markdown_text.splitlines():
        s = line.strip()
        if not s:
            flush(); story.append(Spacer(1, 6))
        elif s.startswith("### "):
            flush(); story.append(Paragraph(clean(s[4:]), styles["Heading3"]))
        elif s.startswith("## "):
            flush(); story.append(Paragraph(clean(s[3:]), styles["Heading2"]))
        elif s.startswith("# "):
            flush(); story.append(Paragraph(clean(s[2:]), styles["Title"]))
        elif s.startswith("- "):
            bullets.append(s[2:])
        elif s.startswith("---"):
            flush(); story.append(Spacer(1, 8))
        else:
            flush(); story.append(Paragraph(clean(s), styles["BodyText"]))
    flush()
    doc.build(story)
    return buf.getvalue()


def build_fleet_report(inventory: list[dict], fleet_status: dict[str, dict]) -> str:
    """A fast fleet-wide summary report (uses the precomputed status, no LLM)."""
    alerts = [d for d in inventory if fleet_status.get(d["device_id"], {}).get("alert")]
    monitors = [d for d in inventory
                if fleet_status.get(d["device_id"], {}).get("action") == "Monitor"]

    lines = [
        "# Fleet Safety Report",
        f"*Generated {date.today().isoformat()} · {len(inventory)} devices monitored*",
        "",
        "## Summary",
        f"- 🔴 **Alerts (remove from use):** {len(alerts)}",
        f"- 🟡 **Monitor:** {len(monitors)}",
        f"- 🟢 **Clear:** {len(inventory) - len(alerts) - len(monitors)}",
        "",
        "## Devices requiring action (ALERT)",
    ]
    if alerts:
        for d in alerts:
            dec = fleet_status[d["device_id"]]
            cites = ", ".join(dec.get("citations", [])) or "—"
            lines.append(f"- **{d['device_name']}** ({d['manufacturer']}, {d['department']}) "
                         f"— {dec.get('action')} · recalls: {cites}")
    else:
        lines.append("None.")
    lines += ["", "---", "*Generated locally from public FDA data.*"]
    return "\n".join(lines)
