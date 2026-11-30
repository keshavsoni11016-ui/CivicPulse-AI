# CivicPulse AI — REST API Documentation

Interactive OpenAPI/Swagger documentation is served at `/docs` and ReDoc at `/redoc` when the FastAPI server is running.

## Endpoints Overview

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/health` | Public | Database backend, AI embedding mode, and record count |
| `POST` | `/api/auth/login` | Public | Authenticate user and receive HS256 Bearer token |
| `GET` | `/api/auth/me` | Optional | Current authenticated user profile |
| `GET` | `/api/dashboard/summary` | Public | Live KPIs, weekly trends, department/ward distributions, alerts, activity |
| `GET` | `/api/complaints` | Public | Paginated grievance registry with search & multi-facet filters |
| `POST` | `/api/complaints` | Optional | Submit a new live municipal complaint |
| `GET` | `/api/complaints/{id}` | Public | Complaint details, cluster assignment, recurrence context, related cases |
| `PATCH` | `/api/complaints/{id}` | Officer/Admin | Update complaint status or priority |
| `GET` | `/api/clusters` | Public | Discovered AI clusters, noise bucket, and representative complaints |
| `POST` | `/api/analysis/run` | Optional | Execute/rerun clustering, root-cause, risk, and recommendation pipeline |
| `GET` | `/api/root-causes` | Public | List all root-cause hypotheses |
| `GET` | `/api/root-causes/{id}` | Public | Detailed hypothesis, evidence records, and NetworkX graph JSON |
| `POST` | `/api/root-causes/{id}/verify` | Officer/Admin | Mark human verification status on a hypothesis |
| `GET` | `/api/cross-department-patterns` | Public | Ward-level cross-department co-occurrence summaries |
| `GET` | `/api/hotspots` | Public | Geocoded markers, hotspots, ward density, and missing-GPS notices |
| `GET` | `/api/risks` | Public | Explainable heuristic recurrence risk assessments |
| `GET` | `/api/recommendations` | Public | Preventive action recommendations |
| `POST` | `/api/recommendations/{id}/approve` | Officer/Admin | Approve recommendation and optionally create work order + monitor |
| `POST` | `/api/recommendations/{id}/reject` | Officer/Admin | Reject recommendation with audit note |
| `GET` | `/api/work-orders` | Public | List coordinated work orders and audit history |
| `POST` | `/api/work-orders` | Officer/Admin | Manually create a work order |
| `PATCH` | `/api/work-orders/{id}` | Officer/Admin | Update work order progress, status, or officer |
| `GET` | `/api/interventions` | Public | Post-intervention pre/post complaint monitoring & feedback |
| `POST` | `/api/interventions/{id}/verify` | Officer/Admin | Verify effectiveness or flag recurrence / unresolved root cause |
| `POST` | `/api/feedback` | Public | Submit citizen feedback for a ward or intervention |
| `GET` | `/api/evaluation` | Public | ARI, NMI, Homogeneity, Completeness vs `ground_truth.csv` |
| `GET` | `/api/reports/analytics` | Public | Department performance and ward recurrence analytics |
| `GET` | `/api/reports/export` | Public | Download CSV intelligence report |
| `GET` | `/api/admin/status` | Public | Database, AI engine, weights, and synthetic/live dataset counts |
| `GET` | `/api/admin/departments` | Public | List municipal departments |
| `POST` | `/api/admin/departments` | Admin | Create new department |
| `GET` | `/api/admin/users` | Admin | List RBAC accounts |
| `GET` | `/api/admin/audit-logs` | Public | Recent system audit logs |
| `POST` | `/api/admin/import-csv` | Admin | Idempotent CSV dataset upload |
