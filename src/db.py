"""
The system database (SQLite).

This is what turns the project from a prototype (loose JSON files) into a real
system. One local database file (data/watchdog.db) holds everything:

  - devices      : the hospital inventory
  - users        : accounts + roles (for login)
  - verdicts     : a history of every safety check run
  - remediation  : the team's work-item status per device
  - audit_log    : who did what, when (compliance)

It's SQLite (zero-setup, local, private), written so it can move to PostgreSQL
later with minimal changes.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sqlite3

import bcrypt
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import config


def _hash(password: str) -> str:
    """Hash a password with bcrypt (salted, slow — the production standard)."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _verify(password: str, stored: str) -> bool:
    """Verify a password. Supports legacy SHA-256 hashes for seamless migration."""
    if stored.startswith("$2"):                        # bcrypt hash
        try:
            return bcrypt.checkpw(password.encode(), stored.encode())
        except Exception:
            return False
    return hashlib.sha256(password.encode()).hexdigest() == stored   # legacy SHA-256


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def get_conn():
    """Open a connection, commit on success, always close."""
    config.DATA_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(config.DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    device_id    TEXT PRIMARY KEY,
    device_name  TEXT, manufacturer TEXT, model TEXT,
    department   TEXT, quantity INTEGER
);
CREATE TABLE IF NOT EXISTS users (
    email        TEXT PRIMARY KEY,
    password     TEXT, role TEXT, name TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS verdicts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id    TEXT, action TEXT, alert INTEGER, risk_level TEXT,
    justification TEXT, citations TEXT, created_at TEXT, created_by TEXT
);
CREATE TABLE IF NOT EXISTS remediation (
    device_id    TEXT PRIMARY KEY,
    status       TEXT, assignee TEXT, notes TEXT,
    updated_by   TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT, user TEXT, action TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS notifications (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT, device_id TEXT, message TEXT, level TEXT, seen INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS metrics (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT, agent TEXT, duration_ms REAL
);
"""


def init_db() -> None:
    """Create tables (if missing), seed demo users, import inventory once."""
    with get_conn() as c:
        c.executescript(SCHEMA)
    _seed_users()
    import_devices_from_csv(only_if_empty=True)


# --------------------------------------------------------------------------
# Users
# --------------------------------------------------------------------------
def _seed_users() -> None:
    with get_conn() as c:
        n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if n == 0:
            for email, pw, role, name in [
                ("admin@hospital.org", "admin123", "Admin", "Admin"),
                ("biomed@hospital.org", "biomed123", "Biomed Engineer", "Biomed"),
            ]:
                c.execute("INSERT INTO users VALUES (?,?,?,?,?)",
                          (email, _hash(pw), role, name, _now()))


def get_user(email: str) -> dict | None:
    with get_conn() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (email.lower().strip(),)).fetchone()
        return dict(row) if row else None


def create_user(email: str, password: str, role: str, name: str = "") -> None:
    with get_conn() as c:
        c.execute("INSERT INTO users VALUES (?,?,?,?,?)",
                  (email.lower().strip(), _hash(password), role,
                   name or email.split("@")[0], _now()))


def set_password(email: str, password: str) -> None:
    with get_conn() as c:
        c.execute("UPDATE users SET password=? WHERE email=?",
                  (_hash(password), email.lower().strip()))


def check_password(email: str, password: str) -> bool:
    u = get_user(email)
    if not u or not _verify(password, u["password"]):
        return False
    # Upgrade any legacy SHA-256 hash to bcrypt on successful login.
    if not u["password"].startswith("$2"):
        set_password(email, password)
    return True


# --------------------------------------------------------------------------
# Devices
# --------------------------------------------------------------------------
def import_devices_from_csv(only_if_empty: bool = False) -> int:
    with get_conn() as c:
        if only_if_empty and c.execute("SELECT COUNT(*) FROM devices").fetchone()[0] > 0:
            return 0
        with open(config.INVENTORY_FILE, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        for d in rows:
            c.execute(
                "INSERT OR REPLACE INTO devices VALUES (?,?,?,?,?,?)",
                (d["device_id"], d["device_name"], d["manufacturer"],
                 d.get("model", ""), d.get("department", ""), int(d.get("quantity", 0))),
            )
        return len(rows)


def list_devices() -> list[dict]:
    with get_conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM devices ORDER BY device_id")]


# --------------------------------------------------------------------------
# Verdicts (history of safety checks)
# --------------------------------------------------------------------------
def save_verdict(device_id: str, decision: dict, risk: dict, user: str = "system") -> None:
    with get_conn() as c:
        c.execute(
            "INSERT INTO verdicts (device_id,action,alert,risk_level,justification,"
            "citations,created_at,created_by) VALUES (?,?,?,?,?,?,?,?)",
            (device_id, decision.get("action"), int(bool(decision.get("alert"))),
             risk.get("level"), decision.get("justification"),
             json.dumps(decision.get("citations", [])), _now(), user),
        )


def fleet_latest() -> dict[str, dict]:
    """Latest verdict per device, as {device_id: decision-like dict}."""
    with get_conn() as c:
        rows = c.execute(
            "SELECT v.* FROM verdicts v JOIN (SELECT device_id, MAX(id) mid "
            "FROM verdicts GROUP BY device_id) m ON v.id=m.mid"
        ).fetchall()
    out = {}
    for r in rows:
        out[r["device_id"]] = {
            "action": r["action"], "alert": bool(r["alert"]),
            "risk_level": r["risk_level"], "justification": r["justification"],
            "citations": json.loads(r["citations"] or "[]"),
        }
    return out


# --------------------------------------------------------------------------
# Remediation (team board)
# --------------------------------------------------------------------------
def get_remediation() -> dict[str, dict]:
    with get_conn() as c:
        return {r["device_id"]: dict(r) for r in c.execute("SELECT * FROM remediation")}


def set_remediation(device_id: str, status: str, assignee: str, notes: str, user: str) -> None:
    with get_conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO remediation VALUES (?,?,?,?,?,?)",
            (device_id, status, assignee, notes, user, _now()),
        )


# --------------------------------------------------------------------------
# Audit log
# --------------------------------------------------------------------------
def log_action(user: str, action: str, detail: str = "") -> None:
    with get_conn() as c:
        c.execute("INSERT INTO audit_log (ts,user,action,detail) VALUES (?,?,?,?)",
                  (_now(), user, action, detail))


def recent_audit(limit: int = 200) -> list[dict]:
    with get_conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))]


# --------------------------------------------------------------------------
# Notifications
# --------------------------------------------------------------------------
def add_notification(device_id: str, message: str, level: str = "info") -> None:
    with get_conn() as c:
        c.execute("INSERT INTO notifications (ts,device_id,message,level,seen) VALUES (?,?,?,?,0)",
                  (_now(), device_id, message, level))


def unseen_notifications() -> list[dict]:
    with get_conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM notifications WHERE seen=0 ORDER BY id DESC")]


def mark_notifications_seen() -> None:
    with get_conn() as c:
        c.execute("UPDATE notifications SET seen=1 WHERE seen=0")


# --------------------------------------------------------------------------
# Observability (agent latency metrics)
# --------------------------------------------------------------------------
def record_metric(agent: str, duration_ms: float) -> None:
    with get_conn() as c:
        c.execute("INSERT INTO metrics (ts,agent,duration_ms) VALUES (?,?,?)",
                  (_now(), agent, duration_ms))


def agent_metrics() -> list[dict]:
    """Per-agent latency summary (count, avg, p50, p95)."""
    with get_conn() as c:
        agents = [r[0] for r in c.execute("SELECT DISTINCT agent FROM metrics")]
        out = []
        for a in agents:
            vals = [r[0] for r in c.execute(
                "SELECT duration_ms FROM metrics WHERE agent=? ORDER BY duration_ms", (a,))]
            if not vals:
                continue
            n = len(vals)
            out.append({
                "agent": a, "calls": n,
                "avg_ms": round(sum(vals) / n),
                "p50_ms": round(vals[int(0.5 * (n - 1))]),
                "p95_ms": round(vals[int(0.95 * (n - 1))]),
            })
        return out


def stats() -> dict[str, int]:
    with get_conn() as c:
        return {
            "devices": c.execute("SELECT COUNT(*) FROM devices").fetchone()[0],
            "users": c.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "verdicts": c.execute("SELECT COUNT(*) FROM verdicts").fetchone()[0],
            "audit": c.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0],
        }


# Initialise on import so tables always exist when the app uses the db.
init_db()
