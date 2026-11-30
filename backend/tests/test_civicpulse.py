"""Comprehensive automated test suite for CivicPulse AI (Nivaran Intelligence)."""

from __future__ import annotations

import asyncio
import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.clustering_engine import ClusteringEngine, ClusteringWeights
from app.ai.cross_department_analyzer import compute_cross_department_signal_matrix
from app.ai.embedding_service import EmbeddingService
from app.ai.evaluation_engine import evaluate_clustering_against_ground_truth
from app.ai.geo_temporal_analyzer import compute_geo_similarity_matrix, compute_temporal_similarity_matrix
from app.ai.recurrence_predictor import compute_recurrence_risks
from app.ai.root_cause_engine import generate_root_cause_hypotheses
from app.ai.text_preprocessing import preprocess_text
from app.core.config import get_settings
from app.database.init_db import initialize_database
from app.database.session import Base, db_state
from app.main import create_app
from app.models.models import Complaint
from app.services.analysis_orchestrator import run_full_analysis
from app.services.dataset_importer import import_complaints_csv


@pytest.fixture()
def isolated_db(tmp_path: Path):
    db_file = tmp_path / "test_civicpulse.db"
    db = initialize_database(database_url_override=f"sqlite:///{db_file.as_posix()}")
    yield db
    db.close()
    if db_state.engine is not None:
        db_state.engine.dispose()


class _SyncASGITestClient:
    """Lightweight synchronous wrapper around httpx.ASGITransport for FastAPI integration tests."""

    def __init__(self, app):
        self.app = app

    def request(self, method: str, url: str, **kwargs):
        async def _call():
            transport = httpx.ASGITransport(app=self.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return await client.request(method, url, **kwargs)

        return asyncio.run(_call())

    def get(self, url: str, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self.request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs):
        return self.request("PATCH", url, **kwargs)


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "api_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    db = initialize_database(database_url_override=f"sqlite:///{db_file.as_posix()}")
    db.close()
    app = create_app()
    yield _SyncASGITestClient(app)
    if db_state.engine is not None:
        db_state.engine.dispose()
    get_settings.cache_clear()


def test_text_preprocessing():
    cleaned = preprocess_text("Repeated potholes on JM Rd opp. dispensary!! Waterlog issue.")
    assert "road" in cleaned
    assert "opposite" in cleaned
    assert "waterlogging" in cleaned
    assert "potholes" in cleaned


def test_embedding_tfidf_fallback():
    emb = EmbeddingService(model_name="nonexistent-local-model-xyz")
    vecs, method, note = emb.encode([
        "Underground water pipe leakage and road subsidence near JM Road",
        "Streetlight feeder pillar tripping and traffic signal failure",
        "Overflowing garbage bin choking stormwater drain grate",
        "Pothole cavity reappearing after surface cold mix patch",
    ], force_fallback=True)
    assert vecs.shape[0] == 4
    assert "tfidf" in method
    assert "fallback" in note.lower()


def test_missing_coordinates_do_not_inflate_similarity():
    lats = [18.5308, None, 18.5310]
    lons = [73.8475, None, 73.8478]
    wards = ["Ward 01", "Ward 01", "Ward 01"]
    geo_sim, valid_mask = compute_geo_similarity_matrix(lats, lons, wards)
    assert valid_mask[0, 2] and geo_sim[0, 2] > 0.8
    assert not valid_mask[0, 1] and geo_sim[0, 1] == 0.0


def test_csv_import_missing_values_and_idempotency(isolated_db, tmp_path: Path):
    csv_file = tmp_path / "sample.csv"
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "complaint_id", "created_at", "department", "category", "ward",
            "locality", "latitude", "longitude", "description", "status", "priority", "is_synthetic",
        ])
        w.writeheader()
        w.writerow({
            "complaint_id": "CMP-TEST-01",
            "created_at": "2026-09-01T10:00:00",
            "department": "Roads & Highways",
            "category": "Road Subsidence",
            "ward": "Ward 01 - Shivaji Nagar",
            "locality": "JM Road",
            "latitude": "",
            "longitude": "",
            "description": "Road sinking near JM Road valve pit without GPS coords.",
            "status": "Reopened",
            "priority": "High",
            "is_synthetic": "true",
        })
        w.writerow({
            "complaint_id": "CMP-TEST-02",
            "created_at": "2026-09-02T11:00:00",
            "department": "Water Supply",
            "category": "Underground Pipeline Leak",
            "ward": "Ward 01 - Shivaji Nagar",
            "locality": "JM Road",
            "latitude": "18.5308",
            "longitude": "73.8475",
            "description": "Underground clear water seepage along JM Road curb.",
            "status": "Open",
            "priority": "High",
            "is_synthetic": "true",
        })

    res1 = import_complaints_csv(isolated_db, csv_file)
    assert res1["inserted"] == 2
    assert res1["missing_coordinates"] == 1

    # Second import must be idempotent (0 inserted, 2 duplicates skipped)
    res2 = import_complaints_csv(isolated_db, csv_file)
    assert res2["inserted"] == 0
    assert res2["skipped_duplicates"] == 2


def test_clustering_cross_dept_root_cause_and_evaluation(isolated_db):
    complaints_csv = ROOT_DIR / "output" / "complaints.csv"
    gt_csv = ROOT_DIR / "output" / "ground_truth.csv"
    assert complaints_csv.exists(), "output/complaints.csv must exist"
    assert gt_csv.exists(), "output/ground_truth.csv must exist"

    import_res = import_complaints_csv(isolated_db, complaints_csv)
    assert import_res["inserted"] == 500

    summary = run_full_analysis(isolated_db, force_tfidf_fallback=True)
    assert summary["status"] == "completed"
    assert summary["total_complaints"] == 500
    assert summary["clusters_detected"] >= 5
    assert summary["hypotheses_generated"] >= 5
    assert summary["evaluation_summary"] is not None
    assert summary["evaluation_summary"]["adjusted_rand_index"] > 0.3

    # Verify cross-department signal matrix behaves properly
    sample_c = isolated_db.query(Complaint).limit(20).all()
    geo_sim, mask = compute_geo_similarity_matrix(
        [c.latitude for c in sample_c], [c.longitude for c in sample_c], [c.ward for c in sample_c]
    )
    temp_sim = compute_temporal_similarity_matrix([c.created_at for c in sample_c])
    cross = compute_cross_department_signal_matrix(
        [c.department_name for c in sample_c], [c.ward for c in sample_c], geo_sim, mask, temp_sim
    )
    assert cross.shape == (20, 20)


def test_recurrence_insufficient_evidence_guard():
    now = datetime.now(timezone.utc)
    c1 = Complaint(
        id=1, complaint_id="C1", created_at=now, department_name="Water Supply",
        category="Leak", ward="Ward 99", locality="Isolated Lane",
        description="Single pipe leak", status="Open", priority="Low",
    )
    risks = compute_recurrence_risks([c1])
    assert len(risks) == 1
    assert risks[0]["risk_level"] == "Insufficient Evidence"
    assert risks[0]["heuristic_score"] is None


def test_api_end_to_end_and_work_order_workflow(client: TestClient):
    # Health check
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    # Submit live complaints to form a clusterable mini-pattern
    base = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)
    for idx in range(6):
        dept = "Roads & Highways" if idx % 2 == 0 else "Water Supply"
        cat = "Road Subsidence" if idx % 2 == 0 else "Underground Pipeline Leak"
        desc = (
            "Deep road subsidence pothole reappearing near JM Road bus stop"
            if idx % 2 == 0
            else "Continuous clear water seepage from underground pipe near JM Road bus stop"
        )
        r = client.post("/api/complaints", json={
            "department_name": dept,
            "category": cat,
            "ward": "Ward 01 - Shivaji Nagar",
            "locality": "JM Road",
            "latitude": 18.5308 + idx * 0.0001,
            "longitude": 73.8475 + idx * 0.0001,
            "description": desc,
            "status": "Reopened",
            "priority": "High",
            "created_at": (base + timedelta(days=idx)).isoformat(),
        })
        assert r.status_code == 201

    # Run AI analysis
    run_res = client.post("/api/analysis/run", json={"force_tfidf_fallback": True})
    assert run_res.status_code == 200
    assert run_res.json()["status"] == "completed"

    # Dashboard & root causes
    dash = client.get("/api/dashboard/summary")
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_complaints"] == 6

    recs = client.get("/api/recommendations").json()["items"]
    assert len(recs) >= 1
    rec_id = recs[0]["id"]

    # Unauthenticated approval must fail with 401
    unauth = client.post(f"/api/recommendations/{rec_id}/approve", json={})
    assert unauth.status_code == 401

    # Authenticate as demo admin
    settings = get_settings()
    login = client.post("/api/auth/login", json={
        "username": settings.DEMO_ADMIN_USERNAME,
        "password": settings.DEMO_ADMIN_PASSWORD,
    })
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Approve recommendation -> creates work order + monitoring intervention
    app_res = client.post(
        f"/api/recommendations/{rec_id}/approve",
        json={"notes": "Approved for joint field audit", "assigned_officer": "Er. Deshmukh", "create_work_order": True},
        headers=headers,
    )
    assert app_res.status_code == 200
    wo_id = app_res.json()["work_order"]["id"]

    # Update work order progress to Completed
    patch_res = client.patch(
        f"/api/work-orders/{wo_id}",
        json={"status": "Completed", "notes": "Joint leak & sub-base repair executed."},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "Completed"

    # Verify intervention exists and is NOT auto-declared Verified Effective just because work order closed
    interventions = client.get("/api/interventions").json()["items"]
    assert len(interventions) >= 1
    assert interventions[0]["status"] != "Verified Effective"
    assert interventions[0]["complaints_before_count"] == 6
    assert interventions[0]["recurrence_detected"] is False

    # Now submit 2 post-intervention complaints in the same ward to test recurrence detection
    for r_idx in range(2):
        rec_c = client.post("/api/complaints", json={
            "department_name": "Roads & Highways",
            "category": "Road Subsidence",
            "ward": "Ward 01 - Shivaji Nagar",
            "locality": "JM Road",
            "description": f"Post-repair pothole recurrence #{r_idx + 1} on JM Road.",
            "status": "Reopened",
            "priority": "High",
            "created_at": (datetime.now(timezone.utc) + timedelta(minutes=r_idx + 5)).isoformat(),
        })
        assert rec_c.status_code == 201

    interventions_after = client.get("/api/interventions").json()["items"]
    assert interventions_after[0]["complaints_after_count"] >= 2
    assert interventions_after[0]["recurrence_detected"] is True
    assert interventions_after[0]["unresolved_root_cause_flagged"] is True

    # CSV export, hotspots, risks, analytics, admin status
    hotspots_res = client.get("/api/hotspots")
    assert hotspots_res.status_code == 200
    assert "ward_density" in hotspots_res.json()

    risks_res = client.get("/api/risks")
    assert risks_res.status_code == 200

    analytics_res = client.get("/api/reports/analytics")
    assert analytics_res.status_code == 200

    admin_res = client.get("/api/admin/status")
    assert admin_res.status_code == 200

    csv_res = client.get("/api/reports/export")
    assert csv_res.status_code == 200
    assert "complaint_id" in csv_res.text
