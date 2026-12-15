# 🏥 Device Safety Watchdog

An **agentic-AI platform** that protects hospitals from recalled / dangerous
medical devices.

A hospital's device inventory is checked against **real FDA safety data** by a
crew of AI agents. The system flags dangerous devices with **cited evidence**,
**predicts rising risk with machine learning**, **emails the biomedical team**,
and generates **downloadable safety reports** — served through a **React
dashboard** on top of a **FastAPI** backend.

> **Data is real end-to-end.** Devices come from the FDA's **GUDID** registered-device
> database; they are matched against **real FDA recalls** and **real adverse-event
> reports** (openFDA).

---

## ✨ Features

| Area | What it does |
|---|---|
| 🤖 **Multi-agent crew** | 5 agents (Intake → Investigator → Risk → Regulatory → Critic) orchestrated with **LangGraph**, incl. a self-correcting critic loop |
| 🔧 **Tool calling** | The Investigator agent (LLM) decides to call `search_recalls` / `get_adverse_event_trend` (genuine function calling) |
| 🔍 **RAG** | Semantic search over real FDA recalls — hand-built pipeline (fastembed embeddings + **Qdrant** vector DB, local) |
| 🔌 **MCP server** | Exposes the system as tools any MCP client (e.g. Claude Desktop) can call — see `mcp_server.py` |
| 🧠 **Pluggable LLM** | OpenAI-compatible client — **Groq** by default (fast), or fully local via **Ollama**, or OpenAI/Gemini. Switch in `.env`, no code change |
| 🛡️ **Guardrails** | Deterministic, auditable verdicts grounded in real recall data; ALERT only on *active*, *verified* recalls |
| 🔮 **ML early-warning** | Predicts rising danger from adverse-event trends (scikit-learn) |
| 📧 **Email alerts** | Notifies the biomed team about ALERT devices (safe demo mode saves the email if no SMTP configured) |
| 📊 **Evaluation** | Labeled benchmark: **100% accuracy, precision & recall** on a 12-case test set (`reports/evaluation.json`) |
| 📄 **Reports** | Written device & fleet safety reports, downloadable as PDF |
| 🔐 **Authentication** | JWT login + roles |
| 🖥️ **Dashboard** | React + Vite + Tailwind frontend with interactive charts |
| 📦 **Deployment** | Dockerfile + docker-compose (nginx-served frontend + FastAPI backend) |

See **[HOW_IT_WORKS.md](HOW_IT_WORKS.md)** for a full step-by-step explanation.

---

## 🚀 Quickstart (local)

**1. Backend**
```bash
pip install -r requirements.txt

# choose your LLM in .env (copy from .env.example), e.g.:
#   LLM_PROVIDER=groq
#   LLM_API_KEY=gsk_...

# build the data (one-time)
python scripts/build_inventory_gudid.py   # real FDA-registered devices (GUDID)
python scripts/fetch_recalls.py            # real FDA recalls
python -m src.rag.vector_store             # build the search index
python scripts/precompute_fleet.py         # precompute fleet status

uvicorn api:app --port 8000                # API at http://localhost:8000/docs
```

**2. Frontend** (in a second terminal)
```bash
cd frontend
npm install
npm run dev                                # dashboard at http://localhost:5173
```

**Login:** `admin@hospital.org` / `admin123`  (or `biomed@hospital.org` / `biomed123`)

---

## 🐳 Quickstart (Docker)

```bash
# put your LLM key in .env first (LLM_PROVIDER=groq, LLM_API_KEY=...)
docker compose up --build
# open http://localhost:8080
```
nginx serves the built React app and reverse-proxies `/api/*` to the FastAPI backend.

---

## 📁 Structure

```
api.py                 # FastAPI REST API (JWT auth) — the backend
mcp_server.py          # MCP server (exposes the system as tools)
config.py              # central configuration (LLM provider, paths, email)
src/
  data/                # openFDA clients (recalls + adverse events)
  rag/                 # vector search (RAG) — fastembed + Qdrant
  agents/              # the LangGraph agent crew, tools, LLM client, reports
  ml/                  # ML early-warning
  eval/                # evaluation benchmark
  notify_email.py      # email alerts (the agent's real-world action)
  db.py                # SQLite system database
frontend/              # React + Vite + Tailwind dashboard (+ Dockerfile, nginx.conf)
scripts/               # build inventory, fetch recalls, build index, precompute
reports/evaluation.json  # saved benchmark results
Dockerfile · docker-compose.yml
```

> ⚠️ The local vector DB allows one process at a time — don't run the data
> scripts while the API is running (and vice-versa).

---

## 🎓 Skills demonstrated
LLM integration · tool calling / function calling · RAG (from scratch) ·
multi-agent orchestration (LangGraph) · agent self-correction · MCP ·
guardrails & safety engineering · machine learning (trend + anomaly detection) ·
evaluation & benchmarking · real-world data engineering (openFDA) · REST API
design (FastAPI) · JWT authentication · React frontend · containerized deployment.
