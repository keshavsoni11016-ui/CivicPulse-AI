"""Orchestrates the full AI pipeline and persists results cleanly to the database."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.ai.clustering_engine import ClusteringEngine, ClusteringWeights
from app.ai.embedding_service import EmbeddingService
from app.ai.evaluation_engine import evaluate_clustering_against_ground_truth
from app.ai.recommendation_engine import generate_preventive_recommendations
from app.ai.recurrence_predictor import compute_recurrence_risks
from app.ai.root_cause_engine import generate_root_cause_hypotheses
from app.core.config import get_settings
from app.database.init_db import record_audit
from app.models.models import (
    ClusterMembership,
    Complaint,
    ComplaintCluster,
    EvidenceRecord,
    Intervention,
    PreventiveRecommendation,
    RiskAssessment,
    RootCauseHypothesis,
    WorkOrder,
)

_embedding_service: EmbeddingService | None = None


def get_embedding_service() -> EmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        settings = get_settings()
        _embedding_service = EmbeddingService(model_name=settings.EMBEDDING_MODEL_NAME)
    return _embedding_service


def run_full_analysis(
    db: Session,
    actor: str = "system",
    actor_role: str = "system",
    force_tfidf_fallback: bool = False,
    weights: ClusteringWeights | None = None,
) -> dict[str, Any]:
    """Run clustering, root-cause inference, recurrence scoring, and recommendations."""
    complaints = db.query(Complaint).order_by(Complaint.created_at.asc()).all()
    if not complaints:
        return {
            "status": "skipped",
            "reason": "No complaints found in database. Import dataset or submit complaints first.",
            "total_complaints": 0,
        }

    settings = get_settings()
    active_weights = weights or ClusteringWeights(
        semantic=settings.WEIGHT_SEMANTIC,
        geographic=settings.WEIGHT_GEO,
        temporal=settings.WEIGHT_TEMPORAL,
        cross_department=settings.WEIGHT_CROSS_DEPT,
    )

    emb_service = get_embedding_service()
    clustering_engine = ClusteringEngine(embedding_service=emb_service, weights=active_weights)
    cluster_res = clustering_engine.run(complaints, force_tfidf_fallback=force_tfidf_fallback)

    complaint_by_db_id = {c.id: c for c in complaints}
    hypotheses = generate_root_cause_hypotheses(cluster_res, complaint_by_db_id)

    existing_interventions = db.query(Intervention).all()
    risk_assessments = compute_recurrence_risks(
        complaints=complaints,
        interventions=existing_interventions,
        hypotheses=hypotheses,
    )
    recommendations = generate_preventive_recommendations(hypotheses)

    # Preserve existing work orders & non-pending recommendations safely before refreshing AI tables
    db.query(WorkOrder).update({WorkOrder.hypothesis_id: None, WorkOrder.recommendation_id: None})
    db.query(Intervention).update({Intervention.hypothesis_id: None})
    db.query(PreventiveRecommendation).filter(PreventiveRecommendation.status == "Pending Review").delete(synchronize_session=False)
    db.query(EvidenceRecord).delete(synchronize_session=False)
    db.query(RootCauseHypothesis).delete(synchronize_session=False)
    db.query(ClusterMembership).delete(synchronize_session=False)
    db.query(ComplaintCluster).delete(synchronize_session=False)
    db.query(RiskAssessment).delete(synchronize_session=False)
    db.flush()

    cluster_db_by_code: dict[str, ComplaintCluster] = {}
    for clu in cluster_res["clusters"]:
        db_clu = ComplaintCluster(
            cluster_code=clu["cluster_code"],
            cluster_label=clu["cluster_label"],
            title=clu["title"],
            summary=clu["summary"],
            dominant_category=clu["dominant_category"],
            departments_involved=clu["departments_involved"],
            affected_wards=clu["affected_wards"],
            complaint_count=clu["complaint_count"],
            avg_semantic_similarity=clu["avg_semantic_similarity"],
            recurrence_frequency=clu["recurrence_frequency"],
            is_cross_department=clu["is_cross_department"],
            is_noise_bucket=clu["is_noise_bucket"],
            time_range_start=clu["time_range_start"],
            time_range_end=clu["time_range_end"],
            centroid_lat=clu["centroid_lat"],
            centroid_lon=clu["centroid_lon"],
            embedding_method=clu["embedding_method"],
            clustering_method=clu["clustering_method"],
            weights_used=clu["weights_used"],
        )
        db.add(db_clu)
        db.flush()
        cluster_db_by_code[clu["cluster_code"]] = db_clu

    membership_label_by_db_id: dict[int, int] = {}
    for mem in cluster_res["memberships"]:
        clu_obj = cluster_db_by_code[mem["cluster_code"]]
        db.add(
            ClusterMembership(
                cluster_id=clu_obj.id,
                complaint_id=mem["complaint_db_id"],
                membership_score=mem["membership_score"],
                is_representative=mem["is_representative"],
                is_noise=mem["is_noise"],
            )
        )
        membership_label_by_db_id[mem["complaint_db_id"]] = clu_obj.cluster_label

    hyp_db_by_code: dict[str, RootCauseHypothesis] = {}
    for hyp in hypotheses:
        clu_obj = cluster_db_by_code.get(hyp["cluster_code"])
        db_hyp = RootCauseHypothesis(
            hypothesis_code=hyp["hypothesis_code"],
            cluster_id=clu_obj.id if clu_obj else None,
            title=hyp["title"],
            description=hyp["description"],
            infrastructure_domain=hyp["infrastructure_domain"],
            related_departments=hyp["related_departments"],
            affected_wards=hyp["affected_wards"],
            supporting_complaint_ids=hyp["supporting_complaint_ids"],
            geographic_evidence=hyp["geographic_evidence"],
            temporal_evidence=hyp["temporal_evidence"],
            supporting_signals=hyp["supporting_signals"],
            contradictory_or_missing_evidence=hyp["contradictory_or_missing_evidence"],
            confidence_score=hyp["confidence_score"],
            confidence_label=hyp["confidence_label"],
            suggested_investigation=hyp["suggested_investigation"],
            verification_status=hyp["verification_status"],
            graph_payload=hyp["graph_payload"],
        )
        db.add(db_hyp)
        db.flush()
        hyp_db_by_code[hyp["hypothesis_code"]] = db_hyp

        for ev in hyp["evidence_records"]:
            db.add(
                EvidenceRecord(
                    hypothesis_id=db_hyp.id,
                    evidence_type=ev["evidence_type"],
                    summary=ev["summary"],
                    weight=ev["weight"],
                    strength=ev["strength"],
                    metadata_json=ev["metadata_json"],
                )
            )

    for risk in risk_assessments:
        clu_obj = cluster_db_by_code.get(risk["cluster_code"]) if risk.get("cluster_code") else None
        hyp_obj = hyp_db_by_code.get(risk["hypothesis_code"]) if risk.get("hypothesis_code") else None
        db.add(
            RiskAssessment(
                ward=risk["ward"],
                locality=risk["locality"],
                department_name=risk["department_name"],
                cluster_id=clu_obj.id if clu_obj else None,
                hypothesis_id=hyp_obj.id if hyp_obj else None,
                risk_level=risk["risk_level"],
                heuristic_score=risk["heuristic_score"],
                complaint_frequency=risk["complaint_frequency"],
                mean_interval_days=risk["mean_interval_days"],
                unresolved_count=risk["unresolved_count"],
                prior_interventions_count=risk["prior_interventions_count"],
                cross_dept_count=risk["cross_dept_count"],
                contributing_factors=risk["contributing_factors"],
                methodology_disclaimer=risk["methodology_disclaimer"],
            )
        )

    existing_rec_codes = {r[0] for r in db.query(PreventiveRecommendation.recommendation_code).all()}
    saved_recs = 0
    for rec in recommendations:
        hyp_obj = hyp_db_by_code.get(rec["hypothesis_code"])
        if not hyp_obj:
            continue
        code = rec["recommendation_code"]
        if code in existing_rec_codes:
            code = f"{code}-R{len(existing_rec_codes) + 1}"
        existing_rec_codes.add(code)
        db.add(
            PreventiveRecommendation(
                recommendation_code=code,
                hypothesis_id=hyp_obj.id,
                title=rec["title"],
                action_description=rec["action_description"],
                departments_involved=rec["departments_involved"],
                suggested_joint_inspection=rec["suggested_joint_inspection"],
                priority=rec["priority"],
                status=rec["status"],
            )
        )
        saved_recs += 1

    evaluation = evaluate_clustering_against_ground_truth(
        complaints=complaints,
        membership_by_complaint_db_id=membership_label_by_db_id,
        ground_truth_csv_path=settings.GROUND_TRUTH_CSV_PATH,
    )

    non_noise_clusters = [c for c in cluster_res["clusters"] if not c["is_noise_bucket"]]
    record_audit(
        db,
        actor=actor,
        actor_role=actor_role,
        action="AI_ANALYSIS_EXECUTED",
        entity_type="AnalysisPipeline",
        details={
            "total_complaints": len(complaints),
            "clusters_detected": len(non_noise_clusters),
            "noise_complaints": cluster_res["noise_count"],
            "hypotheses_generated": len(hypotheses),
            "recommendations_generated": saved_recs,
            "embedding_method": cluster_res["embedding_method"],
            "clustering_method": cluster_res["clustering_method"],
        },
    )
    db.commit()

    return {
        "status": "completed",
        "total_complaints": len(complaints),
        "clusters_detected": len(non_noise_clusters),
        "noise_complaints": cluster_res["noise_count"],
        "hypotheses_generated": len(hypotheses),
        "risk_assessments_generated": len(risk_assessments),
        "recommendations_generated": saved_recs,
        "embedding_method": cluster_res["embedding_method"],
        "embedding_note": cluster_res["embedding_note"],
        "clustering_method": cluster_res["clustering_method"],
        "weights": cluster_res["weights"],
        "evaluation_summary": evaluation.get("metrics") if evaluation.get("available") else None,
    }
