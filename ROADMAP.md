# Build Roadmap — Device Safety Watchdog

Plain-English plan. Each phase gives you something that **works and can be demoed**.
Build in order; don't jump ahead.

---

## ✅ Phase 1 — Get real FDA data in  (DONE)
**Goal:** prove we can pull real recall data for a hospital's devices.
- [x] Project structure
- [x] Sample hospital inventory (`data/sample_inventory.csv`)
- [x] openFDA client (`src/data/openfda.py`)
- [x] Fetch script (`scripts/fetch_recalls.py`) → saves `data/recalls.json`
- **Result:** 663 real recall records pulled. ✅
- **Demo:** run `python scripts/fetch_recalls.py` and watch real FDA data arrive.

---

## 🔜 Phase 2 — RAG (make the data searchable by meaning)
**Goal:** so an AI can find the *relevant* recalls, not just keyword matches.
- [ ] Install Ollama + pull models (`llama3.2:3b`, `nomic-embed-text`)
- [ ] Load `recalls.json` into **ChromaDB** (local vector database)
- [ ] Build a retriever: given a device, return the most relevant recall records
- [ ] Add **hybrid search** (keyword + meaning) for exact model/lot numbers
- **Demo:** ask "any issues with the Stryker hip implant?" → get the right recalls back.

---

## ✅ Phase 3 — The agent crew (the heart of the project)  (DONE)
**Goal:** a team of AI agents that investigates each device and decides risk.
- [x] **Intake Agent** — turns a device into smart search queries
- [x] **Investigator Agent** — pulls relevant recalls (uses Phase 2 RAG)
- [x] **Risk Agent** — scores severity (uses FDA Class I/II/III)
- [x] **Regulatory Agent** — decides the action + cites evidence
- [x] **Critic Agent** — reviews the others; sends back if unsupported (self-correction)
- [x] **Orchestrator** — plain Python loop + the critic loop (LangGraph optional later)
- [x] **Deterministic match-check** — verified/weak/unrelated, so the small model
      can't miss real recalls or invent fake ones
- [x] **Guardrails + finalize** — one consistent, auditable verdict grounded in the
      real FDA recall reason (safety decision never left to the small model alone)
- [x] **Retry logic** — absorbs transient Ollama 500s
- **Result:** Baxter pump → ALERT/High; Medtronic stapler → Monitor/Low. Works. ✅
- **Demo:** `python scripts/run_investigation.py DEV-002`

---

## ✅ Phase 4 — The UI (good-looking dashboard)  (DONE)
**Goal:** the "wow" — watch the AI team work, see alerts clearly.
- [x] Streamlit dashboard (`app.py`): inventory + color-coded risk status
- [x] "Investigation board": each agent's step shown live via on_step callback
- [x] Verdict cards: risk level + plain-language reason + cited FDA recalls (expanders)
- [x] Human approve / dismiss button, results cached to data/results.json
- **Run:** `streamlit run app.py`  →  http://localhost:8501

---

## ✅ Phase 5 — Early-Warning ML layer  (DONE)
**Goal:** predict rising danger before an official recall (real ML).
- [x] `src/data/adverse_events.py` — pulls FDA injury reports as a monthly series
- [x] `src/ml/early_warning.py` — Linear Regression (trend) + Isolation Forest
      (anomalies) → an early-warning score (0–100) + Rising/Stable/Falling
- **Result:** real FDA time-series (166 months) analysed with scikit-learn. ✅

## ✅ Phase 6 — Evaluation benchmark  (DONE)
**Goal:** a real accuracy number.
- [x] `data/eval_set.csv` — labeled recalled vs. clear devices
- [x] `src/eval/benchmark.py` — precision / recall / accuracy / F1 + confusion matrix
- **Result:** Accuracy 92%, Recall 100%, Precision 89%, F1 94% (1 explainable FP). ✅

## ✅ Phase 7 — Interactive multi-page UI  (DONE)
**Goal:** a polished, visual, multi-page dashboard.
- [x] `app.py` — Overview: KPI cards + donut chart + inventory table
- [x] `pages/1_Investigate.py` — live agent crew + cited verdict + human review
- [x] `pages/2_Early_Warning.py` — ML trend chart + anomaly markers + score gauge
- [x] `pages/3_Evaluation.py` — metric cards + confusion-matrix heatmap + per-case table
- **Run:** `streamlit run app.py`  →  http://localhost:8501

## ✅ Phase 8 — Production-ready additions  (DONE)
- [x] **Tool calling** — Investigator agent; the LLM calls `search_recalls` /
      `get_adverse_event_trend` (`src/agents/tools.py`, `chat_with_tools`)
- [x] **Report generation** — device + fleet safety reports, downloadable
      (`src/agents/report.py`, `pages/4_Reports.py`)
- [x] **Authentication** — login + roles (`src/auth.py`)
- [x] **Docker deployment** — `Dockerfile` + `docker-compose.yml` (app + Ollama)
- [x] **UI polish** — theme (`.streamlit/config.toml`), 5 pages, charts
- [x] **One-click launcher** — `run_app.bat` + desktop shortcut (app-window mode)
- [x] **Production README**

## 🔮 Future ideas (optional, to go further)
- [ ] Fleet Safety Score (one weighted risk index)
- [ ] Remediation workflow (Acknowledged → Quarantined → Resolved) + audit log
- [ ] Scheduled auto-monitoring (daily FDA re-check, new-match alerts)
- [ ] Model/lot-level matching (fewer false alarms)
- [ ] PDF export · email notifications · maintenance/calibration tracking

---

## What to say in the interview
> "I built a multi-agent system where a crew of AI agents checks a hospital's
> equipment against real FDA safety data, decides which devices are dangerous,
> and explains each alert with cited evidence — with a critic agent that reviews
> the work and a human approval step. Runs fully locally, tested against real
> past recalls."

## The one thing YOU need to do before Phase 3
Install **Ollama** (the local AI engine) from https://ollama.com, then run:
```
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```
Everything else, we build together.
