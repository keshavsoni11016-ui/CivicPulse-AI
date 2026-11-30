# CivicPulse AI · Nivaran Intelligence

**AI-Powered Grievance Root-Cause Intelligence & Repeat-Complaint Prevention**  
Developed for the **PromptWars × DevLinkHub** challenge.

---

## 1. What the Project Does & Why It Matters
Municipalities receive thousands of complaints across disconnected silos—Roads, Water Supply, Stormwater Drainage, Street Lighting, Solid Waste, and Traffic Signals. Treating symptoms in isolation leads to repeated patching (e.g., filling potholes week after week above a leaking underground water main), wasted public funds, and citizen frustration.

**CivicPulse AI (Nivaran Intelligence)** transforms isolated citizen complaints into connected infrastructure intelligence:
- Correlates complaints across departments using **semantic similarity, geographic proximity, temporal proximity, and cross-department signals**.
- Generates **explainable root-cause hypotheses** backed by a **NetworkX** relationship graph, supporting evidence, contradictory/missing-data flags, and confidence calibration.
- Enforces **human verification** before dispatching coordinated cross-department work orders.
- Tracks **post-intervention recurrence** (before/after complaint counts & citizen feedback) instead of assuming closure equals resolution.

---

## 2. Project Architecture
- **Frontend (`frontend/`)**: React 18, Vite, Tailwind CSS, Recharts, Lucide React, React Router, Leaflet + OpenStreetMap (10 full command-center pages).
- **Backend (`backend/`)**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 ORM, PBKDF2-HMAC-SHA256 + HS256 RBAC authentication.
- **Database**: PostgreSQL primary (`DATABASE_URL`) with automatic local SQLite fallback (`backend/data/civicpulse_local.db`) when PostgreSQL is unavailable.
- **AI Engine (`backend/app/ai/`)**:
  - `text_preprocessing.py`, `embedding_service.py` (`SentenceTransformers` with deterministic `TF-IDF + TruncatedSVD` fallback)
  - `geo_temporal_analyzer.py`, `cross_department_analyzer.py`, `clustering_engine.py` (`HDBSCAN` / `DBSCAN`, never reads `ground_truth.csv`)
  - `root_cause_engine.py` (`NetworkX` relationship graphs + rule-based infrastructure inference)
  - `recurrence_predictor.py`, `recommendation_engine.py`, `evaluation_engine.py`

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/AI_METHODOLOGY.md](docs/AI_METHODOLOGY.md), and [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) for full details.

---

## 3. Setup & Execution Commands

### Environment Configuration
```bash
cp .env.example .env
```
Update `DATABASE_URL`, `SECRET_KEY`, and demo credentials in `.env` as needed.

### Dataset (Module 1)
Synthetic dataset files (500 fictional municipal complaints, explicitly tagged `is_synthetic=true`):
- `output/complaints.csv`
- `output/ground_truth.csv` (used **only** for post-hoc clustering evaluation)

To regenerate if needed:
```bash
python scripts/generate_dataset.py
```

### Backend Setup & Database Initialization
```bash
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
cd ..
backend\.venv\Scripts\python.exe scripts/initialize_database.py
backend\.venv\Scripts\python.exe scripts/import_dataset.py
backend\.venv\Scripts\python.exe scripts/run_analysis.py
```

### Start Backend API Server
```bash
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```
OpenAPI / Swagger UI: `http://127.0.0.1:8000/docs`

### Frontend Setup & Launch
```bash
cd frontend
npm install
npm run dev
```
Production build:
```bash
cd frontend
npm run build
```

### Run Automated Tests
```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_civicpulse.py -v
```

---

## 4. Demo Login Credentials (Local Testing)
Seeded automatically on database initialization (configurable via `.env`):
- **Administrator**: `admin@civicpulse.local` / `CivicPulse#Demo2026`
- **Officer**: `officer@civicpulse.local` / `Officer#Demo2026`

---

## 5. Limitations & Responsible AI Disclaimers
- **Synthetic Demo Data**: The 500 baseline complaints are synthetic and labeled `Synthetic` throughout the UI and database (`is_synthetic=true`).
- **Correlation ≠ Causation**: Root-cause outputs are statistical + rule-based hypotheses requiring human field inspection before work-order approval.
- **Heuristic Risk Scores**: Recurrence risk scores (`0-100`) are explainable operational prioritization heuristics, not scientifically validated probabilities.
- **Missing Coordinates**: ~5% of synthetic records intentionally omit GPS coordinates; the system avoids fabricating coordinates and aggregates those records at the ward level.
- **Ground-Truth Evaluation**: ARI, NMI, Homogeneity, and Completeness measure agreement with synthetic labels in `output/ground_truth.csv`, not real-world root-cause accuracy.
- **Offline Embedding Fallback**: When SentenceTransformers or model weights are unavailable offline, deterministic `TF-IDF + TruncatedSVD` embeddings are used and explicitly disclosed.
