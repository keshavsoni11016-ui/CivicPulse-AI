"""SQLAlchemy ORM models for CivicPulse AI (Nivaran Intelligence)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="officer")  # admin | officer | analyst | viewer
    department_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    head_officer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sla_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaints: Mapped[list["Complaint"]] = relationship("Complaint", back_populates="department_rel")


class Complaint(Base):
    __tablename__ = "complaints"
    __table_args__ = (
        Index("ix_complaints_dept_ward_date", "department_name", "ward", "created_at"),
        Index("ix_complaints_status_priority", "status", "priority"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    department_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    ward: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    locality: Mapped[str | None] = mapped_column(String(160), index=True, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    coords_missing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    cleaned_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), index=True, default="Open", nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="Medium", nullable=False)
    reported_channel: Mapped[str | None] = mapped_column(String(64), nullable=True)
    citizen_feedback_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    resolution_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), default="live_submission", nullable=False)
    extra_fields: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    department_rel: Mapped["Department | None"] = relationship("Department", back_populates="complaints")
    memberships: Mapped[list["ClusterMembership"]] = relationship(
        "ClusterMembership", back_populates="complaint", cascade="all, delete-orphan"
    )
    feedback_entries: Mapped[list["CitizenFeedback"]] = relationship("CitizenFeedback", back_populates="complaint")


class ComplaintCluster(Base):
    __tablename__ = "complaint_clusters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    cluster_label: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    dominant_category: Mapped[str] = mapped_column(String(120), nullable=False)
    departments_involved: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    affected_wards: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    complaint_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_semantic_similarity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    recurrence_frequency: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_cross_department: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_noise_bucket: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    time_range_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_range_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    centroid_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    centroid_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    embedding_method: Mapped[str] = mapped_column(String(80), nullable=False)
    clustering_method: Mapped[str] = mapped_column(String(80), nullable=False)
    weights_used: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    memberships: Mapped[list["ClusterMembership"]] = relationship(
        "ClusterMembership", back_populates="cluster", cascade="all, delete-orphan"
    )
    hypotheses: Mapped[list["RootCauseHypothesis"]] = relationship(
        "RootCauseHypothesis", back_populates="cluster", cascade="all, delete-orphan"
    )


class ClusterMembership(Base):
    __tablename__ = "cluster_memberships"
    __table_args__ = (Index("ix_membership_cluster_complaint", "cluster_id", "complaint_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(ForeignKey("complaint_clusters.id", ondelete="CASCADE"), nullable=False)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, unique=True)
    membership_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_representative: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_noise: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    cluster: Mapped["ComplaintCluster"] = relationship("ComplaintCluster", back_populates="memberships")
    complaint: Mapped["Complaint"] = relationship("Complaint", back_populates="memberships")


class RootCauseHypothesis(Base):
    __tablename__ = "root_cause_hypotheses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hypothesis_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("complaint_clusters.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(280), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    infrastructure_domain: Mapped[str] = mapped_column(String(120), nullable=False)
    related_departments: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    affected_wards: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    supporting_complaint_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    geographic_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    temporal_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_signals: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    contradictory_or_missing_evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_label: Mapped[str] = mapped_column(String(32), nullable=False)
    suggested_investigation: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(48), default="Hypothesis - Requires Verification", nullable=False)
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    graph_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    cluster: Mapped["ComplaintCluster | None"] = relationship("ComplaintCluster", back_populates="hypotheses")
    evidence_records: Mapped[list["EvidenceRecord"]] = relationship(
        "EvidenceRecord", back_populates="hypothesis", cascade="all, delete-orphan"
    )
    recommendations: Mapped[list["PreventiveRecommendation"]] = relationship(
        "PreventiveRecommendation", back_populates="hypothesis", cascade="all, delete-orphan"
    )
    work_orders: Mapped[list["WorkOrder"]] = relationship("WorkOrder", back_populates="hypothesis")
    interventions: Mapped[list["Intervention"]] = relationship("Intervention", back_populates="hypothesis")


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hypothesis_id: Mapped[int] = mapped_column(ForeignKey("root_cause_hypotheses.id", ondelete="CASCADE"), index=True, nullable=False)
    complaint_id: Mapped[int | None] = mapped_column(ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)  # semantic | geographic | temporal | cross_department | rule | contradiction
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    strength: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    hypothesis: Mapped["RootCauseHypothesis"] = relationship("RootCauseHypothesis", back_populates="evidence_records")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ward: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    locality: Mapped[str | None] = mapped_column(String(160), nullable=True)
    department_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("complaint_clusters.id", ondelete="SET NULL"), nullable=True)
    hypothesis_id: Mapped[int | None] = mapped_column(ForeignKey("root_cause_hypotheses.id", ondelete="SET NULL"), nullable=True)
    risk_level: Mapped[str] = mapped_column(String(32), index=True, nullable=False)  # Low | Medium | High | Insufficient Evidence
    heuristic_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    complaint_frequency: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mean_interval_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    unresolved_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    prior_interventions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cross_dept_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    contributing_factors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    methodology_disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PreventiveRecommendation(Base):
    __tablename__ = "preventive_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recommendation_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    hypothesis_id: Mapped[int] = mapped_column(ForeignKey("root_cause_hypotheses.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(260), nullable=False)
    action_description: Mapped[str] = mapped_column(Text, nullable=False)
    departments_involved: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    suggested_joint_inspection: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="High", nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="Pending Review", index=True, nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    hypothesis: Mapped["RootCauseHypothesis"] = relationship("RootCauseHypothesis", back_populates="recommendations")
    work_orders: Mapped[list["WorkOrder"]] = relationship("WorkOrder", back_populates="recommendation")


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    work_order_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    recommendation_id: Mapped[int | None] = mapped_column(ForeignKey("preventive_recommendations.id", ondelete="SET NULL"), nullable=True)
    hypothesis_id: Mapped[int | None] = mapped_column(ForeignKey("root_cause_hypotheses.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(260), nullable=False)
    assigned_department: Mapped[str] = mapped_column(String(120), nullable=False)
    collaborating_departments: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    assigned_officer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ward: Mapped[str | None] = mapped_column(String(120), nullable=True)
    priority: Mapped[str] = mapped_column(String(32), default="High", nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="Created", index=True, nullable=False)
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    audit_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    recommendation: Mapped["PreventiveRecommendation | None"] = relationship("PreventiveRecommendation", back_populates="work_orders")
    hypothesis: Mapped["RootCauseHypothesis | None"] = relationship("RootCauseHypothesis", back_populates="work_orders")
    interventions: Mapped[list["Intervention"]] = relationship("Intervention", back_populates="work_order")


class Intervention(Base):
    __tablename__ = "interventions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    intervention_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id", ondelete="CASCADE"), nullable=False)
    hypothesis_id: Mapped[int | None] = mapped_column(ForeignKey("root_cause_hypotheses.id", ondelete="SET NULL"), nullable=True)
    ward: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    locality: Mapped[str | None] = mapped_column(String(160), nullable=True)
    intervention_type: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="Monitoring", index=True, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    monitoring_window_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    complaints_before_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    complaints_after_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recurrence_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unresolved_root_cause_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    work_order: Mapped["WorkOrder"] = relationship("WorkOrder", back_populates="interventions")
    hypothesis: Mapped["RootCauseHypothesis | None"] = relationship("RootCauseHypothesis", back_populates="interventions")
    feedback_entries: Mapped[list["CitizenFeedback"]] = relationship("CitizenFeedback", back_populates="intervention")


class CitizenFeedback(Base):
    __tablename__ = "citizen_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[int | None] = mapped_column(ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True)
    intervention_id: Mapped[int | None] = mapped_column(ForeignKey("interventions.id", ondelete="SET NULL"), nullable=True)
    ward: Mapped[str] = mapped_column(String(120), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    issue_resolved_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaint: Mapped["Complaint | None"] = relationship("Complaint", back_populates="feedback_entries")
    intervention: Mapped["Intervention | None"] = relationship("Intervention", back_populates="feedback_entries")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(48), nullable=False)
    action: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
