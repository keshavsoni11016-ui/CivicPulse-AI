# CivicPulse AI (Nivaran Intelligence) — System Architecture

## 1. Architectural Overview
CivicPulse AI is a three-tier civic decision-support platform designed to convert siloed municipal citizen complaints into connected infrastructure intelligence, preventive work orders, and post-intervention recurrence verification.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    React + Vite + Tailwind + Leaflet UI                 │
│  10 Command Center Pages (Dashboard, Clustering, Root Cause Graph,      │
│  Geo Map, Risk Predictor, Preventive Actions, Verification, Reports)    │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ REST / JSON (Bearer JWT for writes)
┌───────────────────────────────▼─────────────────────────────────────────┐
│                         FastAPI Backend (backend/)                      │
│  Auth & RBAC (PBKDF2 + HS256 JWT) │ Validation (Pydantic v2) │ OpenAPI  │
├─────────────────────────────────────────────────────────────────────────┤
│                     Modular AI & Analytics Services                     │
│  - Text Preprocessing & Embeddings (SentenceTransformers / TF-IDF+SVD)  │
│  - Multi-Signal Clustering (HDBSCAN / DBSCAN, no ground_truth leakage)  │
│  - Geo-Temporal & Cross-Department Correlation                          │
│  - Rule-Based + NetworkX Root-Cause Hypothesis Engine                   │
│  - Explainable Heuristic Recurrence Risk Predictor                      │
│  - Ground-Truth Post-Hoc Evaluation (ARI, NMI, Homogeneity, Completeness│
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ SQLAlchemy 2.0 ORM
┌───────────────────────────────▼─────────────────────────────────────────┐
│            PostgreSQL Primary / Local SQLite Fallback Database          │
│  13 Normalized Tables (Complaints, Clusters, Hypotheses, Evidence,      │
│  RiskAssessments, Recommendations, WorkOrders, Interventions, AuditLog) │
└─────────────────────────────────────────────────────────────────────────┘
```

## 2. Database Design (`backend/app/models/models.py`)
13 core tables with foreign keys, composite indexes, and timestamps:
- `users`, `departments`: RBAC accounts (`admin`, `officer`) and municipal department SLAs.
- `complaints`: Preserves all CSV fields (`complaint_id`, `created_at`, `department_name`, `category`, `ward`, `locality`, `latitude`, `longitude`, `coords_missing`, `description`, `status`, `priority`, `reported_channel`, `citizen_feedback_rating`, `resolution_days`, `is_synthetic`, `data_source`, `extra_fields`).
- `complaint_clusters`, `cluster_memberships`: AI-discovered density clusters and explicit noise bucket (`cluster_label = -1`).
- `root_cause_hypotheses`, `evidence_records`: Rule-inferred infrastructure hypotheses, serialized NetworkX graph payloads, supporting/contradictory evidence, and human verification status.
- `risk_assessments`: Ward/locality heuristic recurrence scores (or `Insufficient Evidence` when history is sparse).
- `preventive_recommendations`, `work_orders`, `interventions`, `citizen_feedback`, `audit_logs`: Human-in-the-loop approval, multi-department dispatch, post-intervention complaint delta monitoring, and full auditability.

## 3. Database Resilience
`backend/app/database/session.py` attempts to connect to `DATABASE_URL` (PostgreSQL primary). If PostgreSQL is unreachable and `ALLOW_SQLITE_FALLBACK=true`, it transparently falls back to local SQLite (`backend/data/civicpulse_local.db`) and exposes this status in `GET /api/health` and the Settings UI.
