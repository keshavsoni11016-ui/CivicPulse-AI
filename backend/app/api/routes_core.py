"""Core endpoints: health, dashboard summary, complaints, clustering, analysis, root causes, geo."""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.ai.clustering_engine import ClusteringWeights
from app.ai.cross_department_analyzer import summarize_cross_department_pairs
from app.ai.geo_temporal_analyzer import compute_geo_hotspots
from app.ai.text_preprocessing import preprocess_text
from app.core.security import get_current_user_optional, require_roles
from app.database.init_db import record_audit
from app.database.session import db_state, get_db
from app.models.models import (
    AuditLog,
    ClusterMembership,
    Complaint,
    ComplaintCluster,
    Department,
    EvidenceRecord,
    Intervention,
    PreventiveRecommendation,
    RiskAssessment,
    RootCauseHypothesis,
    User,
    WorkOrder,
)
from app.schemas.schemas import AnalysisRunRequest, ComplaintCreate, ComplaintUpdate
from app.services.analysis_orchestrator import get_embedding_service, run_full_analysis

router = APIRouter(prefix="/api", tags=["Core Intelligence"])


def _serialize_complaint(c: Complaint) -> dict:
    mem = c.memberships[0] if c.memberships else None
    clu = mem.cluster if mem else None
    return {
        "id": c.id,
        "complaint_id": c.complaint_id,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "department": c.department_name,
        "category": c.category,
        "ward": c.ward,
        "locality": c.locality,
        "latitude": c.latitude,
        "longitude": c.longitude,
        "coords_missing": c.coords_missing,
        "description": c.description,
        "status": c.status,
        "priority": c.priority,
        "reported_channel": c.reported_channel,
        "citizen_feedback_rating": c.citizen_feedback_rating,
        "resolution_days": c.resolution_days,
        "is_synthetic": c.is_synthetic,
        "data_source": c.data_source,
        "cluster_code": clu.cluster_code if clu else None,
        "cluster_title": clu.title if clu else None,
        "is_noise": mem.is_noise if mem else None,
        "membership_score": mem.membership_score if mem else None,
    }


@router.get("/health", summary="System health, database backend, and AI engine status")
def health_check(db: Session = Depends(get_db)):
    complaint_count = db.query(Complaint).count()
    emb_status = get_embedding_service().status()
    return {
        "status": "ok",
        "service": "CivicPulse AI (Nivaran Intelligence)",
        "database": {
            "backend": db_state.backend_type,
            "fallback_used": db_state.fallback_used,
            "fallback_reason": db_state.fallback_reason,
        },
        "ai_engine": emb_status,
        "complaints_count": complaint_count,
    }


@router.get("/dashboard/summary", summary="Executive dashboard KPIs, charts, alerts, and activity")
def dashboard_summary(db: Session = Depends(get_db)):
    complaints = db.query(Complaint).order_by(Complaint.created_at.asc()).all()
    total = len(complaints)
    resolved = sum(1 for c in complaints if c.status == "Resolved")
    pending = sum(1 for c in complaints if c.status in {"Open", "In Progress", "Escalated"})
    recurring = sum(1 for c in complaints if c.status in {"Reopened", "Escalated"})
    synthetic_count = sum(1 for c in complaints if c.is_synthetic)

    clusters = db.query(ComplaintCluster).filter(ComplaintCluster.is_noise_bucket.is_(False)).all()
    hypotheses = db.query(RootCauseHypothesis).order_by(RootCauseHypothesis.confidence_score.desc()).all()
    high_risks = db.query(RiskAssessment).filter(RiskAssessment.risk_level == "High").all()
    interventions_count = db.query(Intervention).count()
    work_orders_count = db.query(WorkOrder).count()

    # Trends by week
    weekly: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "recurring": 0, "resolved": 0})
    dept_counts = Counter()
    ward_counts = Counter()
    for c in complaints:
        wk = c.created_at.strftime("%Y-W%W") if c.created_at else "Unknown"
        weekly[wk]["total"] += 1
        if c.status in {"Reopened", "Escalated"}:
            weekly[wk]["recurring"] += 1
        if c.status == "Resolved":
            weekly[wk]["resolved"] += 1
        dept_counts[c.department_name] += 1
        ward_counts[c.ward] += 1

    trend_series = [{"period": k, **v} for k, v in sorted(weekly.items())]
    department_distribution = [{"department": k, "count": v} for k, v in dept_counts.most_common()]
    ward_distribution = [{"ward": k, "count": v} for k, v in ward_counts.most_common()]

    recent_alerts = [
        {
            "id": h.id,
            "hypothesis_code": h.hypothesis_code,
            "title": h.title,
            "confidence_score": h.confidence_score,
            "confidence_label": h.confidence_label,
            "departments": h.related_departments,
            "wards": h.affected_wards,
            "supporting_count": len(h.supporting_complaint_ids or []),
            "verification_status": h.verification_status,
        }
        for h in hypotheses[:5]
    ]

    high_priority_issues = [
        _serialize_complaint(c)
        for c in sorted(
            [c for c in complaints if c.priority in {"Critical", "High"} and c.status != "Resolved"],
            key=lambda x: (0 if x.priority == "Critical" else 1, -(x.created_at.timestamp() if x.created_at else 0)),
        )[:6]
    ]

    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(8).all()
    recent_activity = [
        {
            "id": l.id,
            "actor": l.actor,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "created_at": l.created_at.isoformat() if l.created_at else None,
            "details": l.details_json,
        }
        for l in logs
    ]

    return {
        "kpis": {
            "total_complaints": total,
            "resolved_complaints": resolved,
            "pending_complaints": pending,
            "recurring_complaints": recurring,
            "detected_ai_clusters": len(clusters),
            "root_cause_alerts": len(hypotheses),
            "high_risk_hotspots": len(high_risks),
            "preventive_interventions": interventions_count,
            "active_work_orders": work_orders_count,
            "synthetic_complaints": synthetic_count,
        },
        "trends_over_time": trend_series,
        "department_distribution": department_distribution,
        "ward_distribution": ward_distribution,
        "recent_root_cause_alerts": recent_alerts,
        "high_priority_issues": high_priority_issues,
        "recent_activity": recent_activity,
    }


@router.get("/complaints", summary="List complaints with search, filters, and pagination")
def list_complaints(
    search: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    ward: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Complaint).options(joinedload(Complaint.memberships).joinedload(ClusterMembership.cluster))

    if search:
        term = f"%{search.strip()}%"
        q = q.filter(or_(Complaint.complaint_id.ilike(term), Complaint.description.ilike(term), Complaint.locality.ilike(term)))
    if department:
        q = q.filter(Complaint.department_name == department)
    if ward:
        q = q.filter(Complaint.ward == ward)
    if category:
        q = q.filter(Complaint.category == category)
    if status_filter:
        q = q.filter(Complaint.status == status_filter)
    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from)
            q = q.filter(Complaint.created_at >= dt_from)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date_from ISO format")
    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to)
            q = q.filter(Complaint.created_at <= dt_to)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date_to ISO format")

    total = q.count()
    items = q.order_by(Complaint.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    # Available filter facets
    all_depts = [r[0] for r in db.query(Complaint.department_name).distinct().order_by(Complaint.department_name).all()]
    all_wards = [r[0] for r in db.query(Complaint.ward).distinct().order_by(Complaint.ward).all()]
    all_cats = [r[0] for r in db.query(Complaint.category).distinct().order_by(Complaint.category).all()]
    all_statuses = [r[0] for r in db.query(Complaint.status).distinct().order_by(Complaint.status).all()]

    return {
        "items": [_serialize_complaint(c) for c in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "facets": {
            "departments": all_depts,
            "wards": all_wards,
            "categories": all_cats,
            "statuses": all_statuses,
        },
    }


@router.post("/complaints", status_code=status.HTTP_201_CREATED, summary="Register a new municipal complaint")
def create_complaint(
    payload: ComplaintCreate,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    cid = (payload.complaint_id or "").strip()
    if not cid:
        count = db.query(Complaint).count() + 1
        cid = f"CMP-LIVE-{count:04d}-{uuid.uuid4().hex[:4].upper()}"
    if db.query(Complaint).filter(Complaint.complaint_id == cid).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Complaint ID '{cid}' already exists")

    dept = db.query(Department).filter(Department.name == payload.department_name).first()
    if not dept:
        dept = Department(
            code="".join(ch for ch in payload.department_name.upper() if ch.isalpha())[:6] or "GEN",
            name=payload.department_name,
            sla_days=7,
        )
        db.add(dept)
        db.flush()

    coords_missing = payload.latitude is None or payload.longitude is None
    new_c = Complaint(
        complaint_id=cid,
        created_at=payload.created_at or datetime.now(timezone.utc),
        department_id=dept.id,
        department_name=payload.department_name,
        category=payload.category,
        ward=payload.ward,
        locality=payload.locality,
        latitude=payload.latitude,
        longitude=payload.longitude,
        coords_missing=coords_missing,
        description=payload.description.strip(),
        cleaned_description=preprocess_text(payload.description),
        status=payload.status,
        priority=payload.priority,
        reported_channel=payload.reported_channel,
        is_synthetic=payload.is_synthetic,
        data_source="synthetic_manual" if payload.is_synthetic else "live_submission",
    )
    db.add(new_c)
    actor = current_user.username if current_user else "desk_operator"
    actor_role = current_user.role if current_user else "operator"
    record_audit(db, actor=actor, actor_role=actor_role, action="COMPLAINT_CREATED", entity_type="Complaint", entity_id=cid)
    db.commit()
    db.refresh(new_c)
    return _serialize_complaint(new_c)


@router.get("/complaints/{complaint_ref}", summary="Get complaint details, cluster assignment, and related complaints")
def get_complaint_detail(complaint_ref: str, db: Session = Depends(get_db)):
    q = db.query(Complaint).options(joinedload(Complaint.memberships).joinedload(ClusterMembership.cluster))
    if complaint_ref.isdigit():
        c = q.filter(or_(Complaint.id == int(complaint_ref), Complaint.complaint_id == complaint_ref)).first()
    else:
        c = q.filter(Complaint.complaint_id == complaint_ref).first()

    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")

    mem = c.memberships[0] if c.memberships else None
    cluster_info = None
    related = []
    if mem and mem.cluster:
        clu = mem.cluster
        cluster_info = {
            "id": clu.id,
            "cluster_code": clu.cluster_code,
            "title": clu.title,
            "dominant_category": clu.dominant_category,
            "departments_involved": clu.departments_involved,
            "is_noise_bucket": clu.is_noise_bucket,
            "membership_score": mem.membership_score,
            "is_representative": mem.is_representative,
        }
        other_mems = (
            db.query(ClusterMembership)
            .options(joinedload(ClusterMembership.complaint))
            .filter(ClusterMembership.cluster_id == clu.id, ClusterMembership.complaint_id != c.id)
            .limit(10)
            .all()
        )
        related = [_serialize_complaint(om.complaint) for om in other_mems if om.complaint]
    else:
        # Fallback: same-ward complaints as contextual peers
        peers = (
            db.query(Complaint)
            .filter(Complaint.ward == c.ward, Complaint.id != c.id)
            .order_by(Complaint.created_at.desc())
            .limit(8)
            .all()
        )
        related = [_serialize_complaint(p) for p in peers]

    ward_total = db.query(Complaint).filter(Complaint.ward == c.ward).count()
    ward_reopened = db.query(Complaint).filter(Complaint.ward == c.ward, Complaint.status.in_(["Reopened", "Escalated"])).count()

    return {
        "complaint": _serialize_complaint(c),
        "cluster_assignment": cluster_info,
        "recurrence_context": {
            "ward": c.ward,
            "ward_total_complaints": ward_total,
            "ward_reopened_or_escalated": ward_reopened,
            "is_reopened_or_escalated": c.status in {"Reopened", "Escalated"},
        },
        "related_complaints": related,
    }


@router.patch("/complaints/{complaint_ref}", summary="Update complaint status or priority")
def update_complaint(
    complaint_ref: str,
    payload: ComplaintUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "officer")),
):
    c = db.query(Complaint).filter(Complaint.complaint_id == complaint_ref).first()
    if not c and complaint_ref.isdigit():
        c = db.query(Complaint).filter(Complaint.id == int(complaint_ref)).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")

    if payload.status:
        c.status = payload.status
    if payload.priority:
        c.priority = payload.priority
    if payload.department_name:
        c.department_name = payload.department_name
    record_audit(db, actor=current_user.username, actor_role=current_user.role, action="COMPLAINT_UPDATED", entity_type="Complaint", entity_id=c.complaint_id)
    db.commit()
    return _serialize_complaint(c)


@router.get("/clusters", summary="List AI-discovered complaint clusters and noise bucket")
def list_clusters(db: Session = Depends(get_db)):
    clusters = db.query(ComplaintCluster).order_by(ComplaintCluster.is_noise_bucket.asc(), ComplaintCluster.complaint_count.desc()).all()
    results = []
    for clu in clusters:
        reps = (
            db.query(ClusterMembership)
            .options(joinedload(ClusterMembership.complaint))
            .filter(ClusterMembership.cluster_id == clu.id, ClusterMembership.is_representative.is_(True))
            .limit(4)
            .all()
        )
        if not reps and not clu.is_noise_bucket:
            reps = (
                db.query(ClusterMembership)
                .options(joinedload(ClusterMembership.complaint))
                .filter(ClusterMembership.cluster_id == clu.id)
                .limit(3)
                .all()
            )
        results.append({
            "id": clu.id,
            "cluster_code": clu.cluster_code,
            "cluster_label": clu.cluster_label,
            "title": clu.title,
            "summary": clu.summary,
            "dominant_category": clu.dominant_category,
            "departments_involved": clu.departments_involved,
            "affected_wards": clu.affected_wards,
            "complaint_count": clu.complaint_count,
            "avg_semantic_similarity": clu.avg_semantic_similarity,
            "recurrence_frequency": clu.recurrence_frequency,
            "is_cross_department": clu.is_cross_department,
            "is_noise_bucket": clu.is_noise_bucket,
            "time_range_start": clu.time_range_start.isoformat() if clu.time_range_start else None,
            "time_range_end": clu.time_range_end.isoformat() if clu.time_range_end else None,
            "centroid_lat": clu.centroid_lat,
            "centroid_lon": clu.centroid_lon,
            "embedding_method": clu.embedding_method,
            "clustering_method": clu.clustering_method,
            "weights_used": clu.weights_used,
            "representative_complaints": [
                {
                    "complaint_id": m.complaint.complaint_id,
                    "department": m.complaint.department_name,
                    "ward": m.complaint.ward,
                    "description": m.complaint.description,
                    "status": m.complaint.status,
                    "membership_score": m.membership_score,
                }
                for m in reps if m.complaint
            ],
        })
    return {"clusters": results, "total_clusters": sum(1 for r in results if not r["is_noise_bucket"])}


@router.post("/analysis/run", summary="Execute or rerun full AI clustering, root-cause, and risk pipeline")
def trigger_analysis(
    payload: AnalysisRunRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    req = payload or AnalysisRunRequest()
    weights = ClusteringWeights(
        semantic=req.weight_semantic,
        geographic=req.weight_geo,
        temporal=req.weight_temporal,
        cross_department=req.weight_cross_dept,
    )
    actor = current_user.username if current_user else "system_operator"
    actor_role = current_user.role if current_user else "operator"
    return run_full_analysis(
        db=db,
        actor=actor,
        actor_role=actor_role,
        force_tfidf_fallback=req.force_tfidf_fallback,
        weights=weights,
    )


@router.get("/root-causes", summary="List generated root-cause hypotheses")
def list_root_causes(db: Session = Depends(get_db)):
    hyps = db.query(RootCauseHypothesis).order_by(RootCauseHypothesis.confidence_score.desc()).all()
    return {
        "items": [
            {
                "id": h.id,
                "hypothesis_code": h.hypothesis_code,
                "cluster_id": h.cluster_id,
                "title": h.title,
                "description": h.description,
                "infrastructure_domain": h.infrastructure_domain,
                "related_departments": h.related_departments,
                "affected_wards": h.affected_wards,
                "supporting_complaint_count": len(h.supporting_complaint_ids or []),
                "supporting_complaint_ids": h.supporting_complaint_ids,
                "geographic_evidence": h.geographic_evidence,
                "temporal_evidence": h.temporal_evidence,
                "supporting_signals": h.supporting_signals,
                "contradictory_or_missing_evidence": h.contradictory_or_missing_evidence,
                "confidence_score": h.confidence_score,
                "confidence_label": h.confidence_label,
                "suggested_investigation": h.suggested_investigation,
                "verification_status": h.verification_status,
                "verified_by": h.verified_by,
                "verified_at": h.verified_at.isoformat() if h.verified_at else None,
                "graph_payload": h.graph_payload,
            }
            for h in hyps
        ],
        "notice": "All entries are statistical/rule-based hypotheses requiring human field verification before asserting causation.",
    }


@router.get("/root-causes/{hyp_ref}", summary="Get detailed root-cause hypothesis with NetworkX graph and evidence")
def get_root_cause_detail(hyp_ref: str, db: Session = Depends(get_db)):
    if hyp_ref.isdigit():
        h = db.query(RootCauseHypothesis).filter(RootCauseHypothesis.id == int(hyp_ref)).first()
    else:
        h = db.query(RootCauseHypothesis).filter(RootCauseHypothesis.hypothesis_code == hyp_ref).first()
    if not h:
        raise HTTPException(status_code=404, detail="Root-cause hypothesis not found")

    ev_rows = db.query(EvidenceRecord).filter(EvidenceRecord.hypothesis_id == h.id).all()
    sup_ids = (h.supporting_complaint_ids or [])[:30]
    sup_complaints = db.query(Complaint).filter(Complaint.complaint_id.in_(sup_ids)).all() if sup_ids else []

    return {
        "id": h.id,
        "hypothesis_code": h.hypothesis_code,
        "title": h.title,
        "description": h.description,
        "infrastructure_domain": h.infrastructure_domain,
        "related_departments": h.related_departments,
        "affected_wards": h.affected_wards,
        "geographic_evidence": h.geographic_evidence,
        "temporal_evidence": h.temporal_evidence,
        "supporting_signals": h.supporting_signals,
        "contradictory_or_missing_evidence": h.contradictory_or_missing_evidence,
        "confidence_score": h.confidence_score,
        "confidence_label": h.confidence_label,
        "suggested_investigation": h.suggested_investigation,
        "verification_status": h.verification_status,
        "verified_by": h.verified_by,
        "graph_payload": h.graph_payload,
        "evidence_records": [
            {
                "id": e.id,
                "evidence_type": e.evidence_type,
                "summary": e.summary,
                "weight": e.weight,
                "strength": e.strength,
                "metadata": e.metadata_json,
            }
            for e in ev_rows
        ],
        "supporting_complaints": [_serialize_complaint(c) for c in sup_complaints],
    }


@router.post("/root-causes/{hyp_ref}/verify", summary="Human verification of a root-cause hypothesis")
def verify_hypothesis(
    hyp_ref: str,
    status_value: str = Query(default="Verified for Action"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "officer")),
):
    h = db.query(RootCauseHypothesis).filter(RootCauseHypothesis.id == int(hyp_ref)).first() if hyp_ref.isdigit() else db.query(RootCauseHypothesis).filter(RootCauseHypothesis.hypothesis_code == hyp_ref).first()
    if not h:
        raise HTTPException(status_code=404, detail="Root-cause hypothesis not found")
    h.verification_status = status_value
    h.verified_by = current_user.username
    h.verified_at = datetime.now(timezone.utc)
    record_audit(db, actor=current_user.username, actor_role=current_user.role, action="HYPOTHESIS_VERIFIED", entity_type="RootCauseHypothesis", entity_id=h.hypothesis_code, details={"status": status_value})
    db.commit()
    return {"hypothesis_code": h.hypothesis_code, "verification_status": h.verification_status, "verified_by": h.verified_by}


@router.get("/cross-department-patterns", summary="Cross-department co-occurrence patterns by ward")
def cross_dept_patterns(db: Session = Depends(get_db)):
    complaints = db.query(Complaint).all()
    return {"patterns": summarize_cross_department_pairs(complaints)}


@router.get("/hotspots", summary="Geographic markers, hotspots, ward density, and missing-coordinate notices")
def get_hotspots(
    department: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Complaint)
    if department:
        q = q.filter(Complaint.department_name == department)
    if category:
        q = q.filter(Complaint.category == category)
    if date_from:
        try:
            q = q.filter(Complaint.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date_from format")
    if date_to:
        try:
            q = q.filter(Complaint.created_at <= datetime.fromisoformat(date_to))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date_to format")

    complaints = q.all()
    geo_data = compute_geo_hotspots(complaints)
    clusters = db.query(ComplaintCluster).filter(ComplaintCluster.is_noise_bucket.is_(False)).all()
    cluster_markers = [
        {
            "cluster_code": clu.cluster_code,
            "title": clu.title,
            "complaint_count": clu.complaint_count,
            "departments": clu.departments_involved,
            "latitude": clu.centroid_lat,
            "longitude": clu.centroid_lon,
            "is_cross_department": clu.is_cross_department,
        }
        for clu in clusters
        if clu.centroid_lat is not None and clu.centroid_lon is not None
    ]
    return {
        **geo_data,
        "cluster_markers": cluster_markers,
        "total_filtered_complaints": len(complaints),
    }
