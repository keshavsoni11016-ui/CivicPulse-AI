"""Operations endpoints: risks, recommendations, work orders, interventions, evaluation, reports, admin."""

from __future__ import annotations

import csv
import io
from collections import Counter
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.ai.evaluation_engine import evaluate_clustering_against_ground_truth
from app.core.config import get_settings
from app.core.security import require_roles
from app.database.init_db import record_audit
from app.database.session import db_state, get_db
from app.models.models import (
    AuditLog,
    CitizenFeedback,
    ClusterMembership,
    Complaint,
    ComplaintCluster,
    Department,
    Intervention,
    PreventiveRecommendation,
    RiskAssessment,
    RootCauseHypothesis,
    User,
    WorkOrder,
)
from app.schemas.schemas import (
    CitizenFeedbackCreate,
    DepartmentCreate,
    InterventionVerifyRequest,
    RecommendationDecisionRequest,
    WorkOrderCreate,
    WorkOrderPatch,
)
from app.services.analysis_orchestrator import get_embedding_service
from app.services.dataset_importer import import_complaints_csv
from app.services.workflow_service import (
    approve_recommendation,
    refresh_intervention_metrics,
    reject_recommendation,
    update_work_order_progress,
    utcnow,
)

router = APIRouter(prefix="/api", tags=["Operations & Governance"])


@router.get("/risks", summary="List repeat-complaint recurrence risk assessments")
def list_risks(risk_level: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(RiskAssessment)
    if risk_level:
        q = q.filter(RiskAssessment.risk_level == risk_level)
    items = q.all()
    return {
        "items": [
            {
                "id": r.id,
                "ward": r.ward,
                "locality": r.locality,
                "department": r.department_name,
                "cluster_id": r.cluster_id,
                "hypothesis_id": r.hypothesis_id,
                "risk_level": r.risk_level,
                "heuristic_score": r.heuristic_score,
                "complaint_frequency": r.complaint_frequency,
                "mean_interval_days": r.mean_interval_days,
                "unresolved_count": r.unresolved_count,
                "prior_interventions_count": r.prior_interventions_count,
                "cross_dept_count": r.cross_dept_count,
                "contributing_factors": r.contributing_factors,
                "methodology_disclaimer": r.methodology_disclaimer,
            }
            for r in items
        ],
        "summary": {
            "high": sum(1 for r in items if r.risk_level == "High"),
            "medium": sum(1 for r in items if r.risk_level == "Medium"),
            "low": sum(1 for r in items if r.risk_level == "Low"),
            "insufficient_evidence": sum(1 for r in items if r.risk_level == "Insufficient Evidence"),
        },
    }


@router.get("/recommendations", summary="List preventive action recommendations")
def list_recommendations(status_filter: Optional[str] = Query(default=None, alias="status"), db: Session = Depends(get_db)):
    q = db.query(PreventiveRecommendation).options(joinedload(PreventiveRecommendation.hypothesis))
    if status_filter:
        q = q.filter(PreventiveRecommendation.status == status_filter)
    recs = q.order_by(PreventiveRecommendation.id.desc()).all()
    return {
        "items": [
            {
                "id": rec.id,
                "recommendation_code": rec.recommendation_code,
                "hypothesis_id": rec.hypothesis_id,
                "hypothesis_code": rec.hypothesis.hypothesis_code if rec.hypothesis else None,
                "hypothesis_title": rec.hypothesis.title if rec.hypothesis else None,
                "title": rec.title,
                "action_description": rec.action_description,
                "departments_involved": rec.departments_involved,
                "suggested_joint_inspection": rec.suggested_joint_inspection,
                "priority": rec.priority,
                "status": rec.status,
                "reviewed_by": rec.reviewed_by,
                "reviewed_at": rec.reviewed_at.isoformat() if rec.reviewed_at else None,
                "review_notes": rec.review_notes,
            }
            for rec in recs
        ]
    }


@router.post("/recommendations/{rec_id}/approve", summary="Approve preventive recommendation and optionally create work order")
def approve_rec_endpoint(
    rec_id: int,
    payload: RecommendationDecisionRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "officer")),
):
    rec = db.query(PreventiveRecommendation).options(joinedload(PreventiveRecommendation.hypothesis)).filter(PreventiveRecommendation.id == rec_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    req = payload or RecommendationDecisionRequest()
    res = approve_recommendation(
        db=db,
        rec=rec,
        actor=current_user.username,
        actor_role=current_user.role,
        notes=req.notes,
        assigned_officer=req.assigned_officer,
        due_days=req.due_days,
        create_work_order=req.create_work_order,
    )
    wo = res["work_order"]
    return {
        "recommendation_id": rec.id,
        "status": rec.status,
        "reviewed_by": rec.reviewed_by,
        "work_order": {
            "id": wo.id,
            "work_order_code": wo.work_order_code,
            "status": wo.status,
            "assigned_department": wo.assigned_department,
        } if wo else None,
    }


@router.post("/recommendations/{rec_id}/reject", summary="Reject preventive recommendation")
def reject_rec_endpoint(
    rec_id: int,
    payload: RecommendationDecisionRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "officer")),
):
    rec = db.query(PreventiveRecommendation).filter(PreventiveRecommendation.id == rec_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    req = payload or RecommendationDecisionRequest(create_work_order=False)
    updated = reject_recommendation(db=db, rec=rec, actor=current_user.username, actor_role=current_user.role, notes=req.notes)
    return {"recommendation_id": updated.id, "status": updated.status, "reviewed_by": updated.reviewed_by}


@router.get("/work-orders", summary="List coordinated departmental work orders")
def list_work_orders(db: Session = Depends(get_db)):
    orders = db.query(WorkOrder).order_by(WorkOrder.created_at.desc()).all()
    return {
        "items": [
            {
                "id": wo.id,
                "work_order_code": wo.work_order_code,
                "recommendation_id": wo.recommendation_id,
                "hypothesis_id": wo.hypothesis_id,
                "title": wo.title,
                "assigned_department": wo.assigned_department,
                "collaborating_departments": wo.collaborating_departments,
                "assigned_officer": wo.assigned_officer,
                "ward": wo.ward,
                "priority": wo.priority,
                "status": wo.status,
                "due_date": wo.due_date.isoformat() if wo.due_date else None,
                "notes": wo.notes,
                "audit_history": wo.audit_history,
                "created_at": wo.created_at.isoformat() if wo.created_at else None,
            }
            for wo in orders
        ]
    }


@router.post("/work-orders", status_code=status.HTTP_201_CREATED, summary="Create a preventive work order")
def create_work_order(
    payload: WorkOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "officer")),
):
    count = db.query(WorkOrder).count() + 1
    code = f"WO-2026-{count:04d}"
    while db.query(WorkOrder).filter(WorkOrder.work_order_code == code).first():
        count += 1
        code = f"WO-2026-{count:04d}"

    wo = WorkOrder(
        work_order_code=code,
        recommendation_id=payload.recommendation_id,
        hypothesis_id=payload.hypothesis_id,
        title=payload.title,
        assigned_department=payload.assigned_department,
        collaborating_departments=payload.collaborating_departments,
        assigned_officer=payload.assigned_officer,
        ward=payload.ward,
        priority=payload.priority,
        status="Created",
        due_date=payload.due_date,
        notes=payload.notes,
        audit_history=[{"timestamp": utcnow().isoformat(), "actor": current_user.username, "event": "Work order manually created"}],
    )
    db.add(wo)
    db.flush()
    if payload.recommendation_id:
        rec = db.query(PreventiveRecommendation).filter(PreventiveRecommendation.id == payload.recommendation_id).first()
        if rec:
            rec.status = "Work Order Created"
    record_audit(db, actor=current_user.username, actor_role=current_user.role, action="WORK_ORDER_CREATED", entity_type="WorkOrder", entity_id=code)
    db.commit()
    db.refresh(wo)
    return {"id": wo.id, "work_order_code": wo.work_order_code, "status": wo.status}


@router.patch("/work-orders/{wo_id}", summary="Update work order assignment, status, or progress notes")
def patch_work_order(
    wo_id: int,
    payload: WorkOrderPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "officer")),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    updated = update_work_order_progress(
        db=db,
        wo=wo,
        actor=current_user.username,
        actor_role=current_user.role,
        updates=payload.model_dump(exclude_unset=True),
    )
    return {"id": updated.id, "work_order_code": updated.work_order_code, "status": updated.status, "audit_history": updated.audit_history}


@router.get("/interventions", summary="List post-intervention recurrence monitoring records")
def list_interventions(db: Session = Depends(get_db)):
    interventions = (
        db.query(Intervention)
        .options(joinedload(Intervention.work_order), joinedload(Intervention.feedback_entries), joinedload(Intervention.hypothesis))
        .order_by(Intervention.started_at.desc())
        .all()
    )
    items = []
    for inv in interventions:
        refresh_intervention_metrics(db, inv)
        ward_feedback = db.query(CitizenFeedback).filter(CitizenFeedback.ward == inv.ward).order_by(CitizenFeedback.submitted_at.desc()).limit(5).all()
        items.append({
            "id": inv.id,
            "intervention_code": inv.intervention_code,
            "work_order_code": inv.work_order.work_order_code if inv.work_order else None,
            "work_order_status": inv.work_order.status if inv.work_order else None,
            "hypothesis_code": inv.hypothesis.hypothesis_code if inv.hypothesis else None,
            "hypothesis_title": inv.hypothesis.title if inv.hypothesis else None,
            "ward": inv.ward,
            "locality": inv.locality,
            "intervention_type": inv.intervention_type,
            "status": inv.status,
            "started_at": inv.started_at.isoformat() if inv.started_at else None,
            "completed_at": inv.completed_at.isoformat() if inv.completed_at else None,
            "monitoring_window_days": inv.monitoring_window_days,
            "complaints_before_count": inv.complaints_before_count,
            "complaints_after_count": inv.complaints_after_count,
            "recurrence_detected": inv.recurrence_detected,
            "unresolved_root_cause_flagged": inv.unresolved_root_cause_flagged,
            "verification_notes": inv.verification_notes,
            "citizen_feedback": [
                {
                    "id": fb.id,
                    "rating": fb.rating,
                    "comment": fb.comment,
                    "issue_resolved_confirmed": fb.issue_resolved_confirmed,
                    "is_synthetic": fb.is_synthetic,
                    "submitted_at": fb.submitted_at.isoformat() if fb.submitted_at else None,
                }
                for fb in ward_feedback
            ],
        })
    db.commit()
    return {"items": items}


@router.post("/interventions/{inv_id}/verify", summary="Verify post-intervention effectiveness or flag recurrence")
def verify_intervention(
    inv_id: int,
    payload: InterventionVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "officer")),
):
    inv = db.query(Intervention).filter(Intervention.id == inv_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Intervention not found")
    inv.status = payload.status
    inv.verification_notes = payload.verification_notes
    if payload.unresolved_root_cause_flagged is not None:
        inv.unresolved_root_cause_flagged = payload.unresolved_root_cause_flagged
    else:
        inv.unresolved_root_cause_flagged = payload.status in {"Recurrence Detected", "Unresolved Root Cause"}
    record_audit(db, actor=current_user.username, actor_role=current_user.role, action="INTERVENTION_VERIFIED", entity_type="Intervention", entity_id=inv.intervention_code, details={"status": inv.status})
    db.commit()
    return {"id": inv.id, "intervention_code": inv.intervention_code, "status": inv.status, "unresolved_root_cause_flagged": inv.unresolved_root_cause_flagged}


@router.post("/feedback", status_code=status.HTTP_201_CREATED, summary="Submit citizen post-intervention feedback")
def submit_feedback(payload: CitizenFeedbackCreate, db: Session = Depends(get_db)):
    fb = CitizenFeedback(
        intervention_id=payload.intervention_id,
        complaint_id=payload.complaint_id,
        ward=payload.ward,
        rating=payload.rating,
        comment=payload.comment,
        issue_resolved_confirmed=payload.issue_resolved_confirmed,
        is_synthetic=False,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return {"id": fb.id, "ward": fb.ward, "rating": fb.rating}


@router.get("/evaluation", summary="Evaluate clustering assignments against synthetic ground_truth.csv")
def get_evaluation(db: Session = Depends(get_db)):
    settings = get_settings()
    complaints = db.query(Complaint).all()
    memberships = db.query(ClusterMembership).options(joinedload(ClusterMembership.cluster)).all()
    mem_map = {m.complaint_id: m.cluster.cluster_label for m in memberships if m.cluster}
    return evaluate_clustering_against_ground_truth(
        complaints=complaints,
        membership_by_complaint_db_id=mem_map,
        ground_truth_csv_path=settings.GROUND_TRUTH_CSV_PATH,
    )


@router.get("/reports/analytics", summary="Comprehensive department, ward, cluster, and intervention analytics")
def reports_analytics(db: Session = Depends(get_db)):
    complaints = db.query(Complaint).all()
    dept_perf = {}
    for c in complaints:
        d = dept_perf.setdefault(c.department_name, {"department": c.department_name, "total": 0, "resolved": 0, "reopened": 0, "res_days": []})
        d["total"] += 1
        if c.status == "Resolved":
            d["resolved"] += 1
        if c.status in {"Reopened", "Escalated"}:
            d["reopened"] += 1
        if c.resolution_days is not None:
            d["res_days"].append(c.resolution_days)

    dept_list = []
    for d in sorted(dept_perf.values(), key=lambda x: x["total"], reverse=True):
        avg_res = round(sum(d["res_days"]) / len(d["res_days"]), 1) if d["res_days"] else None
        dept_list.append({
            "department": d["department"],
            "total": d["total"],
            "resolved": d["resolved"],
            "resolution_rate_pct": round((d["resolved"] / d["total"]) * 100, 1) if d["total"] else 0.0,
            "reopened_or_escalated": d["reopened"],
            "avg_resolution_days": avg_res,
        })

    ward_counts = Counter(c.ward for c in complaints)
    ward_reopened = Counter(c.ward for c in complaints if c.status in {"Reopened", "Escalated"})
    ward_list = [
        {"ward": w, "total": cnt, "reopened_or_escalated": ward_reopened.get(w, 0)}
        for w, cnt in ward_counts.most_common()
    ]

    interventions = db.query(Intervention).all()
    return {
        "department_performance": dept_list,
        "ward_summary": ward_list,
        "cluster_count": db.query(ComplaintCluster).filter(ComplaintCluster.is_noise_bucket.is_(False)).count(),
        "hypothesis_count": db.query(RootCauseHypothesis).count(),
        "intervention_summary": {
            "total": len(interventions),
            "verified_effective": sum(1 for i in interventions if i.status == "Verified Effective"),
            "recurrence_detected": sum(1 for i in interventions if i.recurrence_detected),
        },
    }


@router.get("/reports/export", summary="Export complaints and cluster intelligence report as CSV")
def export_report_csv(db: Session = Depends(get_db)):
    complaints = (
        db.query(Complaint)
        .options(joinedload(Complaint.memberships).joinedload(ClusterMembership.cluster))
        .order_by(Complaint.created_at.asc())
        .all()
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "complaint_id", "created_at", "department", "category", "ward", "locality",
        "latitude", "longitude", "status", "priority", "cluster_code", "is_noise",
        "is_synthetic", "data_source", "description",
    ])
    for c in complaints:
        mem = c.memberships[0] if c.memberships else None
        clu = mem.cluster if mem else None
        writer.writerow([
            c.complaint_id,
            c.created_at.isoformat() if c.created_at else "",
            c.department_name,
            c.category,
            c.ward,
            c.locality or "",
            c.latitude if c.latitude is not None else "",
            c.longitude if c.longitude is not None else "",
            c.status,
            c.priority,
            clu.cluster_code if clu else "",
            mem.is_noise if mem else "",
            c.is_synthetic,
            c.data_source,
            c.description,
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=civicpulse_intelligence_report.csv"},
    )


@router.get("/admin/status", summary="System status, dataset stats, DB backend, and AI configuration")
def admin_status(db: Session = Depends(get_db)):
    settings = get_settings()
    total = db.query(Complaint).count()
    synth = db.query(Complaint).filter(Complaint.is_synthetic.is_(True)).count()
    missing_gps = db.query(Complaint).filter(Complaint.coords_missing.is_(True)).count()
    return {
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": {
            "backend_type": db_state.backend_type,
            "fallback_used": db_state.fallback_used,
            "fallback_reason": db_state.fallback_reason,
        },
        "ai_engine": get_embedding_service().status(),
        "weights": {
            "semantic": settings.WEIGHT_SEMANTIC,
            "geographic": settings.WEIGHT_GEO,
            "temporal": settings.WEIGHT_TEMPORAL,
            "cross_department": settings.WEIGHT_CROSS_DEPT,
        },
        "dataset": {
            "total_complaints": total,
            "synthetic_complaints": synth,
            "live_complaints": total - synth,
            "missing_gps_records": missing_gps,
            "complaints_csv_path": settings.COMPLAINTS_CSV_PATH,
            "ground_truth_csv_path": settings.GROUND_TRUTH_CSV_PATH,
        },
    }


@router.get("/admin/departments", summary="List municipal departments")
def list_departments(db: Session = Depends(get_db)):
    depts = db.query(Department).order_by(Department.name.asc()).all()
    return {
        "items": [
            {
                "id": d.id,
                "code": d.code,
                "name": d.name,
                "head_officer": d.head_officer,
                "sla_days": d.sla_days,
                "description": d.description,
            }
            for d in depts
        ]
    }


@router.post("/admin/departments", status_code=status.HTTP_201_CREATED, summary="Create a municipal department")
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    if db.query(Department).filter((Department.name == payload.name) | (Department.code == payload.code)).first():
        raise HTTPException(status_code=409, detail="Department code or name already exists")
    d = Department(
        code=payload.code.upper(),
        name=payload.name,
        head_officer=payload.head_officer,
        sla_days=payload.sla_days,
        description=payload.description,
    )
    db.add(d)
    record_audit(db, actor=current_user.username, actor_role=current_user.role, action="DEPARTMENT_CREATED", entity_type="Department", entity_id=d.code)
    db.commit()
    db.refresh(d)
    return {"id": d.id, "code": d.code, "name": d.name}


@router.get("/admin/users", summary="List system user accounts (admin only)")
def list_users(db: Session = Depends(get_db), _user: User = Depends(require_roles("admin"))):
    users = db.query(User).order_by(User.id.asc()).all()
    return {
        "items": [
            {
                "id": u.id,
                "username": u.username,
                "full_name": u.full_name,
                "role": u.role,
                "department_name": u.department_name,
                "is_active": u.is_active,
            }
            for u in users
        ]
    }


@router.get("/admin/audit-logs", summary="View system audit log trail")
def list_audit_logs(limit: int = Query(default=40, ge=1, le=200), db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": l.id,
                "actor": l.actor,
                "actor_role": l.actor_role,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "details": l.details_json,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ]
    }


@router.post("/admin/import-csv", summary="Safely upload and import complaints CSV idempotently")
async def upload_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")
    raw = await file.read()
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV upload exceeds 10 MB limit")

    import tempfile
    from pathlib import Path

    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)
    try:
        summary = import_complaints_csv(db=db, csv_path=tmp_path, actor=current_user.username)
        return summary
    finally:
        tmp_path.unlink(missing_ok=True)
