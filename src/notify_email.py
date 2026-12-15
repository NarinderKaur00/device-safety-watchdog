"""
Email alerts — the agent's "real-world action".

When devices are flagged ALERT (a verified active FDA recall applies), this
notifies the hospital's Biomedical Engineering team by email so they can pull
the affected units from service.

SAFE BY DEFAULT: if no SMTP credentials are configured (config.SMTP_* empty),
the alert email is COMPOSED and SAVED to data/sent_alerts/ instead of being
sent. So the feature always works in a demo, never crashes, and never leaks
anything. Set SMTP_HOST/SMTP_USER/SMTP_PASSWORD in .env to actually send.
"""
from __future__ import annotations

import smtplib
from datetime import datetime
from email.message import EmailMessage
from typing import Any

import config
from src import db


def _alert_devices() -> list[dict[str, Any]]:
    """Devices whose latest verdict is an ALERT, joined with their inventory info."""
    fleet = db.fleet_latest()
    devices = {d["device_id"]: d for d in db.list_devices()}
    out: list[dict[str, Any]] = []
    for device_id, verdict in fleet.items():
        if not verdict.get("alert"):
            continue
        dev = devices.get(device_id, {})
        out.append({
            "device_id": device_id,
            "device_name": dev.get("device_name", device_id),
            "manufacturer": dev.get("manufacturer", ""),
            "model": dev.get("model", ""),
            "department": dev.get("department", ""),
            "quantity": dev.get("quantity", 0),
            "risk_level": verdict.get("risk_level", ""),
            "justification": verdict.get("justification", ""),
            "citations": verdict.get("citations", []),
        })
    order = {"High": 0, "Medium": 1, "Low": 2, "None": 3}   # most serious first
    out.sort(key=lambda d: order.get(d["risk_level"], 9))
    return out


def build_alert_email() -> dict[str, Any]:
    """Compose the alert email (subject + plain-text body) from current ALERTs."""
    alerts = _alert_devices()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    subject = f"[Device Safety Watchdog] {len(alerts)} device(s) need action"

    lines = [
        "AUTOMATED DEVICE SAFETY ALERT",
        f"Generated: {now}",
        "",
        f"{len(alerts)} device(s) in the hospital inventory match an active FDA "
        "recall and require action (remove from use / verify stock).",
        "",
        "=" * 64,
    ]
    for i, d in enumerate(alerts, 1):
        cites = ", ".join(d["citations"]) if d["citations"] else "—"
        lines += [
            f"{i}. {d['device_name']}   [{d['risk_level']} risk]",
            f"   Manufacturer : {d['manufacturer']}",
            f"   Model        : {d['model']}",
            f"   Department   : {d['department']}    Qty: {d['quantity']}",
            f"   FDA recall   : {cites}",
            f"   Why          : {d['justification']}",
            "",
        ]
    lines += [
        "=" * 64,
        "",
        "Action required (Biomedical Engineering): locate the units above, verify "
        "model/lot numbers against the cited FDA recall, and remove affected "
        "devices from service.",
        "",
        "— Device Safety Watchdog (automated)",
    ]
    return {"subject": subject, "body": "\n".join(lines), "count": len(alerts),
            "to": config.ALERT_EMAIL_TO, "from": config.ALERT_EMAIL_FROM}


def send_alert_email() -> dict[str, Any]:
    """
    Send (or, in safe demo mode, save) the alert email, and return what happened.

    - SMTP configured  -> really send the email, mode="sent".
    - SMTP not configured -> save to data/sent_alerts/, mode="saved".
    - No ALERT devices -> do nothing, mode="none".
    """
    email = build_alert_email()
    if email["count"] == 0:
        return {"ok": True, "mode": "none", "count": 0,
                "message": "No devices are on ALERT — no email needed."}

    smtp_ready = bool(config.SMTP_HOST and config.SMTP_USER and config.SMTP_PASSWORD)
    saved_path = None

    if smtp_ready:
        msg = EmailMessage()
        msg["Subject"] = email["subject"]
        msg["From"] = email["from"]
        msg["To"] = email["to"]
        msg.set_content(email["body"])
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as s:
            s.starttls()
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
        mode = "sent"
    else:
        config.SENT_ALERTS_DIR.mkdir(parents=True, exist_ok=True)
        saved_path = config.SENT_ALERTS_DIR / f"alert_{datetime.now():%Y%m%d_%H%M%S}.txt"
        with open(saved_path, "w", encoding="utf-8") as f:
            f.write(f"To: {email['to']}\nFrom: {email['from']}\n"
                    f"Subject: {email['subject']}\n\n{email['body']}")
        mode = "saved"

    db.add_notification("ALERT-EMAIL",
                        f"Alert email for {email['count']} device(s) {mode} to {email['to']}",
                        "alert")
    db.log_action("system", "alert_email",
                  f"{mode} to {email['to']} ({email['count']} devices)")
    return {"ok": True, "mode": mode, "count": email["count"], "to": email["to"],
            "subject": email["subject"],
            "saved_path": str(saved_path) if saved_path else None,
            "body": email["body"]}


if __name__ == "__main__":
    res = send_alert_email()
    print(f"mode={res['mode']}  count={res['count']}  to={res.get('to')}")
    if res.get("saved_path"):
        print(f"saved to: {res['saved_path']}")
    if res.get("body"):
        print("\n" + res["body"])
