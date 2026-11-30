"""Workflow services for preventive approvals, work orders, and post-intervention verification."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.database.init_db import record_audit
from app.models.models import (
    CitizenFeedback,
    Complaint,
    Intervention,
    PreventiveRecommendation,
    RootCauseHypothesis,
    WorkOrder,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _next_code(db: Session, model_cls, col, prefix: str) -> str:
    count = db.query(model_cls).count() + 1
    candidate = f"{prefix}-{count:04d}"
    while db.query(model_cls).filter(col == candidate).first() is not None:
        count += 1
        candidate = f"{prefix}-{count:04d}"
    return candidate


def refresh_intervention_metrics(db: Session, intervention: Intervention) -> Intervention:
    """Recompute real pre/post complaint frequencies in the intervention's ward."""
    started = intervention.started_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    window_start = started - timedelta(days=intervention.monitoring_window_days)
    window_end = started + timedelta(days=intervention.monitoring_window_days)

    ward_complaints = db.query(Complaint).filter(Complaint.ward == intervention.ward).all()
    before_cnt = 0
    after_cnt = 0
    reopened_after = 0
    for c in ward_complaints:
        ts = c.created_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if window_start <= ts < started:
            before_cnt += 1
        elif started <= ts <= window_end:
            after_cnt += 1
            if c.status in {"Reopened", "Escalated", "Open"}:
                reopened_after += 1

    intervention.complaints_before_count = before_cnt
    intervention.complaints_after_count = after_cnt
    intervention.recurrence_detected = after_cnt >= 2 or reopened_after >= 1

    # Do NOT auto-mark successful simply because work order is closed
    if intervention.recurrence_detected and intervention.status not in {"Verified Effective"}:
        intervention.unresolved_root_cause_flagged = True
        if intervention.completed_at is not None and intervention.status == "Monitoring":
            intervention.status = "Recurrence Detected"

    return intervention


def approve_recommendation(
    db: Session,
    rec: PreventiveRecommendation,
    actor: str,
    actor_role: str,
    notes: str | None = None,
    assigned_officer: str | None = None,
    due_days: int = 10,
    create_work_order: bool = True,
) -> dict[str, Any]:
    """Approve recommendation (human verification gate) and optionally dispatch a coordinated work order."""
    rec.status = "Approved"
    rec.reviewed_by = actor
    rec.reviewed_at = utcnow()
    rec.review_notes = notes or "Approved by municipal authority after evidence review."

    if rec.hypothesis_id:
        hyp = db.query(RootCauseHypothesis).filter(RootCauseHypothesis.id == rec.hypothesis_id).first()
        if hyp:
            hyp.verification_status = "Verified for Action"
            hyp.verified_by = actor
            hyp.verified_at = utcnow()

    wo = None
    if create_work_order:
        depts = rec.departments_involved or ["General Municipal"]
        primary_dept = depts[0]
        collab_depts = depts[1:] if len(depts) > 1 else []
        ward = None
        if rec.hypothesis and rec.hypothesis.affected_wards:
            ward = rec.hypothesis.affected_wards[0]

        wo_code = _next_code(db, WorkOrder, WorkOrder.work_order_code, "WO-2026")
        wo = WorkOrder(
            work_order_code=wo_code,
            recommendation_id=rec.id,
            hypothesis_id=rec.hypothesis_id,
            title=rec.title,
            assigned_department=primary_dept,
            collaborating_departments=collab_depts,
            assigned_officer=assigned_officer or "Joint Taskforce Lead",
            ward=ward,
            priority=rec.priority,
            status="Created",
            due_date=utcnow() + timedelta(days=due_days),
            notes=notes or rec.action_description,
            audit_history=[
                {
                    "timestamp": utcnow().isoformat(),
                    "actor": actor,
                    "event": f"Work order created from approved recommendation {rec.recommendation_code}",
                }
            ],
        )
        db.add(wo)
        db.flush()
        rec.status = "Work Order Created"

        if ward:
            inv_code = _next_code(db, Intervention, Intervention.intervention_code, "INT-2026")
            inv = Intervention(
                intervention_code=inv_code,
                work_order_id=wo.id,
                hypothesis_id=rec.hypothesis_id,
                ward=ward,
                intervention_type=rec.suggested_joint_inspection[:150],
                status="Monitoring",
                started_at=utcnow(),
                monitoring_window_days=30,
                verification_notes="Monitoring initialized upon work-order creation; awaiting field completion and post-intervention tracking.",
            )
            refresh_intervention_metrics(db, inv)
            db.add(inv)

    record_audit(
        db,
        actor=actor,
        actor_role=actor_role,
        action="RECOMMENDATION_APPROVED",
        entity_type="PreventiveRecommendation",
        entity_id=rec.recommendation_code,
        details={"work_order_code": wo.work_order_code if wo else None},
    )
    db.commit()
    return {"recommendation": rec, "work_order": wo}


def reject_recommendation(
    db: Session,
    rec: PreventiveRecommendation,
    actor: str,
    actor_role: str,
    notes: str | None = None,
) -> PreventiveRecommendation:
    rec.status = "Rejected"
    rec.reviewed_by = actor
    rec.reviewed_at = utcnow()
    rec.review_notes = notes or "Rejected during administrative review."

    if rec.hypothesis_id:
        hyp = db.query(RootCauseHypothesis).filter(RootCauseHypothesis.id == rec.hypothesis_id).first()
        if hyp and hyp.verification_status == "Hypothesis - Requires Verification":
            hyp.verification_status = "Rejected Hypothesis"
            hyp.verified_by = actor
            hyp.verified_at = utcnow()

    record_audit(
        db,
        actor=actor,
        actor_role=actor_role,
        action="RECOMMENDATION_REJECTED",
        entity_type="PreventiveRecommendation",
        entity_id=rec.recommendation_code,
        details={"notes": rec.review_notes},
    )
    db.commit()
    return rec


def update_work_order_progress(
    db: Session,
    wo: WorkOrder,
    actor: str,
    actor_role: str,
    updates: dict[str, Any],
) -> WorkOrder:
    changes = []
    for field in ("status", "assigned_officer", "assigned_department", "priority", "notes", "due_date"):
        if updates.get(field) is not None:
            old_val = getattr(wo, field)
            new_val = updates[field]
            if old_val != new_val:
                setattr(wo, field, new_val)
                changes.append(f"{field}: {old_val} -> {new_val}")

    history = list(wo.audit_history or [])
    history.append({
        "timestamp": utcnow().isoformat(),
        "actor": actor,
        "event": "; ".join(changes) if changes else "Work order updated",
    })
    wo.audit_history = history

    # Ensure intervention exists and updates when work order progresses or completes
    inv = db.query(Intervention).filter(Intervention.work_order_id == wo.id).first()
    if wo.status in {"In Progress", "Completed"} and inv is None and wo.ward:
        inv = Intervention(
            intervention_code=_next_code(db, Intervention, Intervention.intervention_code, "INT-2026"),
            work_order_id=wo.id,
            hypothesis_id=wo.hypothesis_id,
            ward=wo.ward,
            intervention_type=wo.title[:150],
            status="Monitoring",
            started_at=utcnow(),
            monitoring_window_days=30,
        )
        db.add(inv)
        db.flush()

    if inv is not None:
        if wo.status == "Completed":
            inv.completed_at = inv.completed_at or utcnow()
            if inv.status == "Planned":
                inv.status = "Monitoring"
            # Explicitly do NOT declare Verified Effective automatically when work order closes
            inv.verification_notes = (
                "Work order marked Completed. Post-intervention complaint monitoring remains active; "
                "human verification required before closing root-cause risk."
            )
        refresh_intervention_metrics(db, inv)

    if wo.recommendation_id and wo.status == "Completed":
        rec = db.query(PreventiveRecommendation).filter(PreventiveRecommendation.id == wo.recommendation_id).first()
        if rec:
            rec.status = "Completed"

    record_audit(
        db,
        actor=actor,
        actor_role=actor_role,
        action="WORK_ORDER_UPDATED",
        entity_type="WorkOrder",
        entity_id=wo.work_order_code,
        details={"changes": changes},
    )
    db.commit()
    db.refresh(wo)
    return wo
