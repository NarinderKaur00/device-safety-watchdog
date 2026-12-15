"""
Central configuration for the Device Safety Watchdog.

Everything the project needs to know (where files live, which model to use,
which FDA endpoint to call) is in one place, so you never hunt through the code.
Values that change between local and Docker can be set via environment variables.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load variables from a local .env file (if present) into the environment.
load_dotenv()

# ---------------------------------------------------------------------------
# Folders
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
RECALLS_FILE = DATA_DIR / "recalls.json"          # downloaded FDA recalls
INVENTORY_FILE = DATA_DIR / "sample_inventory.csv"  # the hospital's devices
VECTOR_DB_DIR = DATA_DIR / "vector_db"            # local vector database (Phase 2)
FLEET_STATUS_FILE = DATA_DIR / "fleet_status.json"  # precomputed fast fleet scan
DB_FILE = DATA_DIR / "watchdog.db"                  # SQLite system database

# ---------------------------------------------------------------------------
# openFDA API (https://open.fda.gov/apis/device/)
# These are PUBLIC endpoints. No API key needed for light use.
# ---------------------------------------------------------------------------
OPENFDA_BASE = "https://api.fda.gov/device"
RECALL_ENDPOINT = f"{OPENFDA_BASE}/enforcement.json"   # device recalls / enforcement
EVENT_ENDPOINT = f"{OPENFDA_BASE}/event.json"          # adverse events (MAUDE)
# openFDA allows up to 1000 records per request without a key.
MAX_RECORDS_PER_REQUEST = 100
# Optional openFDA API key (free, only for higher rate limits). Data is public.
OPENFDA_API_KEY = os.environ.get("OPENFDA_API_KEY", "")

# ---------------------------------------------------------------------------
# Local LLM (Ollama) — used from Phase 3 onward (the agents' "brain")
# Install Ollama from https://ollama.com, then: `ollama pull llama3.2:3b`
# Note: embeddings (RAG) use fastembed locally — see src/rag/vector_store.py —
# so no Ollama embedding model is needed.
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Security (JWT auth for the API)
# ---------------------------------------------------------------------------
JWT_SECRET = os.environ.get("JWT_SECRET", "dev-insecure-secret-change-in-production")
JWT_EXP_MINUTES = int(os.environ.get("JWT_EXP_MINUTES", "720"))   # token lifetime (12h)

OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")

# The LLM is accessed through an OpenAI-COMPATIBLE API, so the SAME code works
# with Ollama (local), Groq, OpenAI, or Gemini. Pick one in .env with
# LLM_PROVIDER; switch anytime without touching code.
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "ollama").lower()

#                 base_url,                                         default key,  default model
_PROVIDERS = {
    "ollama": (f"{OLLAMA_BASE_URL}/v1",                            "ollama",     "llama3.2:3b"),
    "groq":   ("https://api.groq.com/openai/v1",                   "",           "qwen/qwen3.8-27b"),
    "openai": ("https://api.openai.com/v1",                        "",           "gpt-4o-mini"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "",   "gemini-1.5-flash"),
}
_base, _key, _model = _PROVIDERS.get(LLM_PROVIDER, _PROVIDERS["ollama"])

# Explicit .env values win; otherwise fall back to the provider defaults.
LLM_BASE_URL = os.environ.get("LLM_BASE_URL") or _base
LLM_API_KEY = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY") or _key or "x"
LLM_MODEL = os.environ.get("LLM_MODEL") or _model

# ---------------------------------------------------------------------------
# Email alerts — notify the biomedical-engineering team about ALERT devices.
#
# SAFE BY DEFAULT: if no SMTP credentials are set, alert emails are SAVED to
# data/sent_alerts/ instead of being sent. The feature always works in a demo,
# never crashes, and never leaks anything. To really send, set the SMTP_* vars
# in .env (e.g. a Gmail address + app password).
# ---------------------------------------------------------------------------
ALERT_EMAIL_TO = os.environ.get("ALERT_EMAIL_TO", "biomed@hospital.org")
ALERT_EMAIL_FROM = os.environ.get("ALERT_EMAIL_FROM", "watchdog@hospital.org")
SMTP_HOST = os.environ.get("SMTP_HOST", "")          # e.g. smtp.gmail.com
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")          # your email address
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")  # Gmail "app password"
SENT_ALERTS_DIR = DATA_DIR / "sent_alerts"           # where demo-mode emails are saved
