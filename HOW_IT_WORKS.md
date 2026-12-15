# How the Device Safety Watchdog Works — Full Walkthrough

A plain-English, step-by-step explanation of the whole system. Read top to bottom
and you'll understand every part (and be ready for viva questions).

---

## 1. What it does (one line)
It checks a hospital's medical devices against real FDA safety data, flags the
dangerous ones with cited evidence, and predicts rising danger using ML — all
running locally on your laptop.

---

## 2. The big picture (data flow)

```
                     ┌─────────────────────────────────────────────┐
                     │              FDA (openFDA API)               │
                     │   recalls  +  adverse-event reports (public) │
                     └───────────────┬─────────────────┬───────────┘
                                     │                 │
                recalls.json ◄───────┘                 └──────► adverse events
                     │                                             │
          ┌──────────▼───────────┐                      ┌──────────▼───────────┐
          │  RAG index (Qdrant)  │                      │  ML early-warning    │
          │  semantic search     │                      │  (regression +       │
          │  over 663 recalls    │                      │   isolation forest)  │
          └──────────┬───────────┘                      └──────────┬───────────┘
                     │                                             │
          ┌──────────▼───────────────────────────┐                │
          │        AI AGENT CREW (local LLM)      │                │
          │  Intake→Investigator→Risk→Regulatory  │                │
          │  →Critic→Finalize (+ guardrails)      │                │
          └──────────┬────────────────────────────┘               │
                     │                                             │
                     └──────────────┬──────────────────────────────┘
                                    ▼
                     ┌─────────────────────────────┐
                     │   Dashboard (Streamlit)     │
                     │  Overview · Investigate ·   │
                     │  Early Warning · Evaluation │
                     └─────────────────────────────┘
```

---

## 3. Step by step — what each part does

### STEP 1 — Get the data (`src/data/`)
- **`openfda.py`** calls the FDA's public recall API and downloads real recall
  records (which devices were declared dangerous, why, and how serious).
- **`scripts/fetch_recalls.py`** runs that for the hospital's devices and saves
  **`data/recalls.json`** (663 real records).
- **`adverse_events.py`** downloads each device's injury-report history over time
  (used later by the ML layer).

### STEP 2 — Make recalls searchable by meaning (`src/rag/vector_store.py`)
This is **RAG** (Retrieval-Augmented Generation):
1. Each recall is turned into a short text.
2. **fastembed** converts that text into a 384-number "meaning vector" (local, no cloud).
3. **Qdrant** (a local vector database) stores the vectors.
4. `search("hip implant problem")` embeds the query and returns the closest
   recalls — so it finds matches by *meaning*, not just exact words.

### STEP 3 — The AI agent crew (`src/agents/crew.py`)
A team of **5 agents**, each is the local LLM (Ollama) given one job:

| Agent | Job |
|---|---|
| 📝 **Intake** | turns a device into good search queries |
| 🔍 **Investigator** | pulls the most relevant real recalls (uses STEP 2 RAG) |
| ⚠️ **Risk** | judges severity from the FDA recall class |
| 📋 **Regulatory** | decides the action and cites evidence |
| 🧐 **Critic** | reviews the others; if weak, sends it back (self-correction) |
| ✅ **Finalize** | issues the final, consistent, auditable verdict |

**Two reliability tricks (important):**
- **Deterministic match-check** (`_match_strength`): plain code decides if a recall
  truly matches this device (same maker + device type + semantically close),
  labelled `verified` / `weak` / `unrelated`. The small LLM can't fake or miss this.
- **Guardrails + status gate** (`_finalize`): the *final* verdict is rule-based, not
  left to the small model. It only raises **ALERT** for an **active** (Ongoing)
  Class I/II recall; terminated/partial matches become **Monitor**. Every verdict
  quotes the real recall reason, so it's always grounded in evidence.

### STEP 4 — The ML early-warning layer (`src/ml/early_warning.py`)
This *predicts* danger before an official recall:
1. Takes a device's monthly adverse-event counts (STEP 1).
2. **Linear Regression** measures the trend (going up?).
3. **Isolation Forest** flags unusual spike months (anomalies).
4. Combines them into an **early-warning score (0–100)** and a status
   (Rising / Stable / Falling).

### STEP 5 — The evaluation benchmark (`src/eval/benchmark.py`)
Proves it works with a number:
- `data/eval_set.csv` lists devices we KNOW were recalled vs. clearly clear.
- The system runs on each; we compute **accuracy, precision, recall, F1** and a
  confusion matrix.
- Result: **Accuracy 92%, Recall 100%, Precision 89%, F1 94%**.

### STEP 6 — The dashboard (`app.py` + `pages/`)
A 4-page Streamlit web app:
- **Overview** — fleet status (loads the precomputed `data/fleet_status.json`), KPIs, donut chart.
- **Investigate** — run the agent crew live on one device, see each step + cited verdict.
- **Early Warning** — the ML trend chart + anomaly markers + score gauge.
- **Evaluation** — the accuracy metrics + confusion-matrix heatmap.

---

## 4. A concrete example (end to end)

You open **Investigate** and pick **Baxter Infusion Pump → Run**:

1. **Intake** → queries: `"Baxter Sigma Spectrum infusion pump recall"`, …
2. **Investigator** → RAG returns real Baxter pump recalls, each labelled
   `verified` / `weak` by the match-check.
3. **Risk** → "High" (there is a verified Class I recall).
4. **Regulatory** → "ALERT – remove from use", cites the recall number.
5. **Critic** → checks the cited recalls are truly verified; approves (or sends back).
6. **Finalize** → because it's an **active Class I** verified recall →
   🔴 **ALERT**, grounded in the real recall reason, citing `Z-0121-2021`.

You see the verdict card, expand the FDA citation, and click **Approve**.

---

## 5. How to run it

```bash
# one-time setup
pip install -r requirements.txt            # Python libraries
# install Ollama from https://ollama.com, then:
ollama pull llama3.2:3b                     # the local AI brain

# build the data (one-time; already done)
python scripts/fetch_recalls.py            # download FDA recalls
python -m src.rag.vector_store             # build the search index
python scripts/generate_inventory.py       # make the 104-device inventory
python scripts/precompute_fleet.py         # precompute fleet status

# run the app
streamlit run app.py                       # -> http://localhost:8501
```

> ⚠️ The local vector DB allows one program at a time: don't run the scripts while
> the dashboard is open (and vice-versa).

---

## 6. Skills this project demonstrates
LLM (local, Ollama) · RAG (semantic search) · multi-agent systems · agent
self-correction (critic loop) · guardrails / safety engineering · machine learning
(regression + anomaly detection) · evaluation & benchmarking · data engineering
(FDA API) · an interactive multi-page UI — **all running locally, privately.**
