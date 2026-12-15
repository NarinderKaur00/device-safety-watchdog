# Local Setup Guide — Device Safety Watchdog

How to install and run the project locally. There are two parts: a **backend**
(Python API) and a **frontend** (React). Plus **Ollama** for the local AI.

---

## 1. Prerequisites (install once)

| Tool | Version | Check |
|---|---|---|
| **Python** | 3.12+ | `python --version` |
| **Node.js** | 20+ | `node --version` |
| **Ollama** | latest | download from https://ollama.com |

After installing Ollama, pull the AI model (one-time, ~2 GB):
```bash
ollama pull llama3.2:3b
```

---

## 2. First-time setup

### Backend (Python)
From the project root:
```bash
# (optional) a virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows

# install Python dependencies
pip install -r requirements.txt
```

### Build the data (one-time — already done on this machine)
```bash
python scripts/fetch_recalls.py        # download real FDA recalls
python -m src.rag.vector_store         # build the search index (slow once)
python scripts/generate_inventory.py   # create the hospital inventory
python scripts/precompute_fleet.py     # precompute fleet status
```

### Frontend (React)
```bash
cd frontend
npm install
cd ..
```

---

## 3. Run it (every time)

Make sure the **Ollama app is running** (it starts the AI engine), then:

**Option A — one click (Windows):** double-click **`run_app.bat`**
(or the "Device Safety Watchdog" desktop shortcut). It starts both servers and
opens the app.

**Option B — manual (two terminals):**
```bash
# terminal 1 — backend API
python -m uvicorn api:app --port 8000

# terminal 2 — frontend
cd frontend
npm run dev
```

Then open **http://localhost:5173**

**Login:** `admin@hospital.org` / `admin123`

---

## 4. Stop it
- If you used `run_app.bat`: close the two terminal windows it opened.
- If manual: press `Ctrl+C` in each terminal.

---

## 5. Useful extras
- **API docs (Swagger):** http://localhost:8000/docs
- **Run the daily monitor manually:** `python scripts/monitor.py`
- **See a demo notification:** `python scripts/monitor.py --demo` (then reload Overview)
- **MCP server (for Claude Desktop):** `python mcp_server.py` (config in the file header)

---

## 6. Troubleshooting

| Problem | Fix |
|---|---|
| "Could not reach Ollama" | Start the Ollama app; check `ollama list` shows `llama3.2:3b` |
| Port 8000 or 5173 already in use | Stop the old process, or run on another port |
| "storage already accessed by another instance" | Only one program can use the vector DB at a time — don't run `monitor.py` / `precompute_fleet.py` while the API is running |
| React shows no data | Make sure the API (port 8000) is running |
| `llama-server binary not found` | Ollama install broke — reinstall from https://ollama.com (your model is kept) |

---

## 7. What runs where
| Part | Command | URL |
|---|---|---|
| Backend API | `uvicorn api:app --port 8000` | http://localhost:8000 |
| Frontend (React) | `npm run dev` (in `frontend/`) | http://localhost:5173 |
| Local AI | Ollama app | http://localhost:11434 |
