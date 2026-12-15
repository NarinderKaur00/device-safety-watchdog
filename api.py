"""
REST API — exposes the Device Safety Watchdog over HTTP (makes it a platform).

Run:  uvicorn api:app --port 8000
Docs: http://localhost:8000/docs   (interactive Swagger UI, auto-generated)

Most endpoints read the system database (SQLite) and run alongside the dashboard.
/check runs a live safety check (uses the vector DB), so run it when the dashboard
is not holding the vector DB (or use a Qdrant server in production).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

import config
from src import db

app = FastAPI(title="Device Safety Watchdog API", version="1.0",
              description="Query hospital medical-device safety against FDA data.")

# Allow the React dev server (and others) to call the API.
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# JWT auth — issue a signed token on login, require it on every other request
# ---------------------------------------------------------------------------
PUBLIC_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}


def create_token(email: str, role: str) -> str:
    payload = {
        "sub": email, "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=config.JWT_EXP_MINUTES),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


@app.middleware("http")
async def require_jwt(request: Request, call_next):
    path = request.url.path
    # Public: health, docs, all /auth/* routes, and CORS preflight.
    if request.method == "OPTIONS" or path in PUBLIC_PATHS or path.startswith("/auth"):
        return await call_next(request)

    auth = request.headers.get("Authorization", "")
    token = auth[7:].strip() if auth.startswith("Bearer ") else ""
    try:
        request.state.user = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
    except Exception:
        return JSONResponse({"detail": "Not authenticated"}, status_code=401)
    return await call_next(request)


# ---------------------------------------------------------------------------
# Auth (used by the React frontend)
# ---------------------------------------------------------------------------
class LoginReq(BaseModel):
    email: str
    password: str


class RegisterReq(BaseModel):
    email: str
    password: str
    role: str = "Biomed Engineer"


class ResetReq(BaseModel):
    email: str
    new_password: str


@app.post("/auth/login")
def login(r: LoginReq):
    if db.check_password(r.email, r.password):
        u = db.get_user(r.email)
        db.log_action(u["email"], "login", "api")
        token = create_token(u["email"], u["role"])
        return {"ok": True, "token": token,
                "user": {"email": u["email"], "name": u["name"], "role": u["role"]}}
    raise HTTPException(status_code=401, detail="Invalid email or password")


@app.post("/auth/register")
def register(r: RegisterReq):
    email = r.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if len(r.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    if db.get_user(email):
        raise HTTPException(status_code=409, detail="An account with that email already exists.")
    db.create_user(email, r.password, r.role)
    db.log_action(email, "account_created", f"role={r.role}")
    return {"ok": True, "message": "Account created — you can sign in now."}


@app.post("/auth/reset")
def reset(r: ResetReq):
    if not db.get_user(r.email):
        raise HTTPException(status_code=404, detail="No account found with that email.")
    if len(r.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    db.set_password(r.email, r.new_password)
    db.log_action(r.email.strip().lower(), "password_reset", "api")
    return {"ok": True, "message": "Password reset — sign in with your new password."}


@app.get("/health")
def health():
    return {"status": "ok", **db.stats()}


@app.get("/devices")
def devices():
    """The hospital device inventory."""
    return db.list_devices()


@app.get("/fleet")
def fleet():
    """Latest safety verdict for every device."""
    return db.fleet_latest()


@app.get("/device/{device_id}")
def device(device_id: str):
    """A device plus its latest verdict."""
    devs = {d["device_id"]: d for d in db.list_devices()}
    if device_id not in devs:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"device": devs[device_id], "verdict": db.fleet_latest().get(device_id)}


@app.get("/audit")
def audit(limit: int = 50):
    """Recent audit-log entries."""
    return db.recent_audit(limit)


class CheckRequest(BaseModel):
    device_name: str
    manufacturer: str
    model: str = ""


@app.post("/check")
def check(req: CheckRequest):
    """Run a live safety check for a device (needs the vector DB)."""
    from src.eval.benchmark import quick_state
    state = quick_state(req.model_dump())
    db.log_action("api", "check", f"{req.manufacturer} {req.device_name} -> {state['decision']['action']}")
    return {"risk": state["risk"], "decision": state["decision"]}


# ---------------------------------------------------------------------------
# Device model used by several endpoints
# ---------------------------------------------------------------------------
class DeviceReq(BaseModel):
    device_id: str = ""
    device_name: str
    manufacturer: str
    model: str = ""
    department: str = ""
    quantity: int = 0


# ---------------------------------------------------------------------------
# Investigate (full agent crew — slow, needs Ollama + vector DB)
# ---------------------------------------------------------------------------
@app.post("/investigate")
def investigate_endpoint(r: DeviceReq):
    from src.agents.crew import investigate
    state = investigate(r.model_dump(), verbose=False)
    db.save_verdict(r.device_id or r.device_name, state["decision"], state["risk"], "api")
    db.log_action("api", "investigation", f"{r.device_id} -> {state['decision']['action']}")
    return {"risk": state["risk"], "decision": state["decision"],
            "evidence": state["evidence"], "trace": state["trace"],
            "revisions": state.get("revisions", 0)}


# ---------------------------------------------------------------------------
# Early-warning ML
# ---------------------------------------------------------------------------
@app.post("/early-warning")
def early_warning(r: DeviceReq):
    from src.ml.early_warning import predict_device
    return predict_device(r.model_dump())


# ---------------------------------------------------------------------------
# Evaluation benchmark
# ---------------------------------------------------------------------------
@app.get("/evaluation")
def evaluation():
    from src.eval.benchmark import run_benchmark
    return run_benchmark()


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
@app.get("/report/fleet")
def report_fleet():
    from src.agents.report import build_fleet_report
    return {"markdown": build_fleet_report(db.list_devices(), db.fleet_latest())}


@app.post("/report/device")
def report_device(r: DeviceReq):
    from src.agents.report import build_device_report
    res = build_device_report(r.model_dump())
    return {"markdown": res["markdown"]}


class PdfReq(BaseModel):
    markdown: str
    filename: str = "report.pdf"


@app.post("/pdf")
def to_pdf(r: PdfReq):
    from fastapi.responses import Response
    from src.agents.report import build_pdf
    return Response(build_pdf(r.markdown), media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={r.filename}"})


# ---------------------------------------------------------------------------
# Team board (remediation)
# ---------------------------------------------------------------------------
@app.get("/remediation")
def get_remediation():
    return db.get_remediation()


class RemediationReq(BaseModel):
    device_id: str
    status: str
    assignee: str = ""
    notes: str = ""
    user: str = "api"


@app.post("/remediation")
def set_remediation(r: RemediationReq):
    db.set_remediation(r.device_id, r.status, r.assignee, r.notes, r.user)
    db.log_action(r.user, "remediation_update", f"{r.device_id} -> {r.status}")
    return {"ok": True}


# ---------------------------------------------------------------------------
# Observability, audit, notifications
# ---------------------------------------------------------------------------
@app.get("/metrics")
def metrics():
    return db.agent_metrics()


@app.get("/notifications")
def notifications():
    return db.unseen_notifications()


# ---------------------------------------------------------------------------
# Alert email — the agent's real-world action: notify Biomedical Engineering
# about every ALERT device. Safe by default (saves the email unless SMTP is set).
# ---------------------------------------------------------------------------
@app.post("/alerts/email")
def alerts_email():
    """Send (or save, in safe demo mode) an alert email for all ALERT devices."""
    from src.notify_email import send_alert_email
    return send_alert_email()


@app.get("/alerts/preview")
def alerts_preview():
    """Preview the alert email that WOULD be sent, without sending/saving it."""
    from src.notify_email import build_alert_email
    return build_alert_email()


@app.post("/notifications/seen")
def notifications_seen():
    db.mark_notifications_seen()
    return {"ok": True}
