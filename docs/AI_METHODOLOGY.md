# CivicPulse AI — AI Methodology & Explainability

## 1. Multi-Signal Clustering (`clustering_engine.py`)
Clustering runs strictly on observable complaint fields (`description`, `latitude`, `longitude`, `ward`, `created_at`, `department_name`). **`output/ground_truth.csv` is never read during clustering.**

### Signal Components & Configurable Starting Weights
- **Semantic Similarity (default 40%)**:
  - Primary: `SentenceTransformer('all-MiniLM-L6-v2')` L2-normalized embeddings.
  - Deterministic Local Fallback: `TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True)` + `TruncatedSVD` + L2 normalization when SentenceTransformers or model weights are unavailable offline. The active method (`sentence-transformers:...` vs `tfidf-svd-fallback`) is always disclosed in API responses and UI.
  - Cosine similarity `[-1, 1]` is linearly mapped to `[0, 1]`.
- **Geographic Proximity (default 25%)**:
  - Haversine great-circle distance converted via `exp(-d_km / 0.85)`.
  - **Missing GPS Handling**: When either complaint lacks GPS coordinates, `geo_sim` is `0.0` (never imputed to `1.0`). Same-ward matches contribute at most a conservative `0.30` ward fallback factor while keeping the denominator fixed at total configured weights so missing signals never inflate similarity or confidence.
- **Temporal Proximity (default 15%)**:
  - Exponential decay `exp(-|dt_days| / 14.0)`.
- **Cross-Department Co-Occurrence (default 20%)**:
  - Activates **only** between *different* departments exhibiting spatial and temporal alignment (`spatial >= 0.15` and `temporal >= 0.15`), weighted by physical infrastructure interaction priors (e.g., Water Supply + Roads, Stormwater + Solid Waste, Power + Traffic Signals). Same-department pairs receive `0.0` on this channel so clustering never collapses purely onto department labels.

### Density Clustering & Noise
Pairwise similarity `S` is converted to distance `D = clip(1 - S, 0, 1)` and clustered via `sklearn.cluster.HDBSCAN(metric='precomputed')` (with `DBSCAN` fallback if needed). Isolated complaints are preserved in an explicit `-1` noise bucket (`CLU-NOISE`).

## 2. Root-Cause Hypothesis Generation (`root_cause_engine.py`)
Kept strictly separate from unsupervised ML clustering:
- Evaluates domain infrastructure rules against each discovered cluster's involved departments and cleaned text signals.
- Builds a directed **NetworkX** graph connecting `Complaint -> Department -> Cluster -> InfrastructureIssue -> RootCauseHypothesis`, attaching explicit human-readable `reason` strings to every edge.
- Surfaces both **supporting signals** and **contradictory or missing evidence** (e.g., missing GPS counts, single-department limitations, already-resolved tickets).
- Every generated insight is labeled `Hypothesis - Requires Verification` and requires human approval before dispatching preventive work orders.

## 3. Heuristic Recurrence Risk Predictor (`recurrence_predictor.py`)
Computes an explainable `0-100` operational heuristic (`Low < 36`, `Medium 36-61.9`, `High >= 62`) from volume, inter-complaint time compression, unresolved/reopened ratio, cross-department overlap, and post-intervention recurrence. Zones with `< 3` records or `< 1 day` span report **`Insufficient Evidence`** instead of fabricating a score. It is explicitly documented as a prioritization heuristic, not a calibrated probability.

## 4. Ground-Truth Evaluation (`evaluation_engine.py`)
Compares saved cluster assignments against `output/ground_truth.csv` using Adjusted Rand Index (ARI), Normalized Mutual Information (NMI), Homogeneity, and Completeness. These metrics measure agreement with synthetic reference labels—not real-world root-cause accuracy.
