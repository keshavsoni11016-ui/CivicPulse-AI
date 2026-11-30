"""Multi-signal AI clustering engine using HDBSCAN/DBSCAN without ground-truth leakage."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
from sklearn.cluster import DBSCAN, HDBSCAN

from app.ai.cross_department_analyzer import compute_cross_department_signal_matrix
from app.ai.embedding_service import EmbeddingService
from app.ai.geo_temporal_analyzer import compute_geo_similarity_matrix, compute_temporal_similarity_matrix
from app.ai.text_preprocessing import preprocess_text


@dataclass
class ClusteringWeights:
    """Initial configurable multi-signal weights (not universal constants)."""

    semantic: float = 0.40
    geographic: float = 0.25
    temporal: float = 0.15
    cross_department: float = 0.20

    def as_dict(self) -> dict[str, float]:
        return {
            "semantic": self.semantic,
            "geographic": self.geographic,
            "temporal": self.temporal,
            "cross_department": self.cross_department,
        }


class ClusteringEngine:
    """Combines semantic, geographic, temporal, and cross-department signals for clustering."""

    def __init__(self, embedding_service: EmbeddingService, weights: ClusteringWeights | None = None) -> None:
        self.embedding_service = embedding_service
        self.weights = weights or ClusteringWeights()

    def run(self, complaints: Sequence[Any], force_tfidf_fallback: bool = False) -> dict[str, Any]:
        """Cluster complaints strictly from observable complaint fields (never ground_truth.csv)."""
        n = len(complaints)
        if n == 0:
            return {
                "clusters": [],
                "memberships": [],
                "embedding_method": "none",
                "clustering_method": "none",
                "noise_count": 0,
                "total_complaints": 0,
                "weights": self.weights.as_dict(),
            }

        texts = [c.cleaned_description or preprocess_text(c.description) for c in complaints]
        embeddings, emb_method, emb_note = self.embedding_service.encode(texts, force_fallback=force_tfidf_fallback)

        # Cosine similarity in [-1, 1] normalized cleanly to [0, 1]
        sem_raw = np.clip(embeddings @ embeddings.T, -1.0, 1.0)
        sem_sim = np.clip((sem_raw + 1.0) / 2.0, 0.0, 1.0)
        np.fill_diagonal(sem_sim, 1.0)

        lats = [c.latitude for c in complaints]
        lons = [c.longitude for c in complaints]
        wards = [c.ward for c in complaints]
        depts = [c.department_name for c in complaints]
        timestamps = [c.created_at for c in complaints]

        geo_sim, geo_valid_mask = compute_geo_similarity_matrix(lats, lons, wards, decay_km=0.85)
        temp_sim = compute_temporal_similarity_matrix(timestamps, decay_days=14.0)
        cross_sim = compute_cross_department_signal_matrix(depts, wards, geo_sim, geo_valid_mask, temp_sim)

        # Ward-match fallback signal capped conservatively ONLY when GPS coordinates are missing
        # Denominator stays full weight_total so missing GPS does NOT falsely boost similarity!
        ward_fallback = np.zeros((n, n), dtype=np.float32)
        for i in range(n):
            for j in range(i + 1, n):
                if not geo_valid_mask[i, j] and wards[i] and wards[i] == wards[j]:
                    ward_fallback[i, j] = ward_fallback[j, i] = 0.30

        effective_geo = np.where(geo_valid_mask, geo_sim, ward_fallback)

        w = self.weights
        total_w = max(1e-6, w.semantic + w.geographic + w.temporal + w.cross_department)
        combined_sim = (
            w.semantic * sem_sim
            + w.geographic * effective_geo
            + w.temporal * temp_sim
            + w.cross_department * cross_sim
        ) / total_w
        combined_sim = np.clip(combined_sim, 0.0, 1.0)
        np.fill_diagonal(combined_sim, 1.0)

        distance_matrix = np.clip(1.0 - combined_sim, 0.0, 1.0).astype(np.float64)
        np.fill_diagonal(distance_matrix, 0.0)

        clustering_method = "HDBSCAN(precomputed)"
        if n < 8:
            labels = np.zeros(n, dtype=int) if n >= 3 else np.full(n, -1, dtype=int)
            clustering_method = "small-batch-fallback"
        else:
            min_cluster_size = max(5, min(12, n // 30))
            clusterer = HDBSCAN(
                min_cluster_size=min_cluster_size,
                min_samples=3,
                metric="precomputed",
                cluster_selection_epsilon=0.22,
                allow_single_cluster=False,
                copy=True,
            )
            labels = clusterer.fit_predict(distance_matrix)

            # Fallback to DBSCAN if HDBSCAN marks nearly everything noise on sparse data
            unique_non_noise = [lbl for lbl in set(labels) if lbl != -1]
            if len(unique_non_noise) == 0:
                dbscan = DBSCAN(eps=0.35, min_samples=3, metric="precomputed")
                labels = dbscan.fit_predict(distance_matrix)
                clustering_method = "DBSCAN(precomputed-fallback)"

        # Build structured cluster summaries + memberships
        label_to_indices: dict[int, list[int]] = {}
        for idx, lbl in enumerate(labels):
            label_to_indices.setdefault(int(lbl), []).append(idx)

        clusters_out = []
        memberships_out = []

        # Order real clusters by size descending, keep noise (-1) at end
        ordered_labels = sorted([l for l in label_to_indices if l != -1], key=lambda l: len(label_to_indices[l]), reverse=True)
        if -1 in label_to_indices:
            ordered_labels.append(-1)

        for lbl in ordered_labels:
            idxs = label_to_indices[lbl]
            is_noise = lbl == -1
            c_objs = [complaints[i] for i in idxs]
            dept_counts = Counter(c.department_name for c in c_objs)
            ward_counts = Counter(c.ward for c in c_objs)
            cat_counts = Counter(c.category for c in c_objs)

            dominant_cat = cat_counts.most_common(1)[0][0]
            depts_list = [d for d, _ in dept_counts.most_common()]
            wards_list = [wd for wd, _ in ward_counts.most_common()]

            sub_sem = sem_sim[np.ix_(idxs, idxs)]
            if len(idxs) > 1:
                triu_idx = np.triu_indices(len(idxs), k=1)
                avg_sem = float(np.mean(sub_sem[triu_idx]))
            else:
                avg_sem = 1.0

            sub_comb = combined_sim[np.ix_(idxs, idxs)]
            member_scores = np.mean(sub_comb, axis=1) if len(idxs) > 1 else np.ones(len(idxs))
            rep_local_indices = set(np.argsort(-member_scores)[:3].tolist()) if not is_noise else set()

            times = sorted(c.created_at for c in c_objs if c.created_at is not None)
            t_start = times[0] if times else None
            t_end = times[-1] if times else None
            span_weeks = max(1.0, ((t_end - t_start).total_seconds() / 86400.0) / 7.0) if (t_start and t_end) else 1.0
            reopened_cnt = sum(1 for c in c_objs if c.status in {"Reopened", "Escalated"})
            rec_freq = round((len(c_objs) / span_weeks) + (reopened_cnt * 0.25), 2)

            valid_lats = [c.latitude for c in c_objs if c.latitude is not None and c.longitude is not None]
            valid_lons = [c.longitude for c in c_objs if c.latitude is not None and c.longitude is not None]
            c_lat = round(float(np.mean(valid_lats)), 6) if valid_lats else None
            c_lon = round(float(np.mean(valid_lons)), 6) if valid_lons else None

            if is_noise:
                code = "CLU-NOISE"
                title = "Unclustered / Isolated Complaints (Noise)"
                summary = f"{len(c_objs)} isolated complaints did not exhibit sufficient multi-signal density to join a recurring crisis cluster."
            else:
                code = f"CLU-{lbl + 1:03d}"
                top_ward = wards_list[0]
                dept_tag = "Cross-Dept" if len(depts_list) > 1 else depts_list[0]
                title = f"{top_ward}: {dominant_cat} ({dept_tag})"
                summary = (
                    f"{len(c_objs)} complaints across {len(depts_list)} department(s) in {', '.join(wards_list[:2])}. "
                    f"Dominant category: {dominant_cat}. Avg semantic similarity: {avg_sem:.2f}."
                )

            clusters_out.append({
                "cluster_code": code,
                "cluster_label": lbl,
                "title": title,
                "summary": summary,
                "dominant_category": dominant_cat,
                "departments_involved": depts_list,
                "affected_wards": wards_list,
                "complaint_count": len(c_objs),
                "avg_semantic_similarity": round(avg_sem, 4),
                "recurrence_frequency": rec_freq,
                "is_cross_department": (not is_noise) and len(depts_list) > 1,
                "is_noise_bucket": is_noise,
                "time_range_start": t_start,
                "time_range_end": t_end,
                "centroid_lat": c_lat,
                "centroid_lon": c_lon,
                "embedding_method": emb_method,
                "clustering_method": clustering_method,
                "weights_used": self.weights.as_dict(),
                "member_complaint_db_ids": [c.id for c in c_objs],
            })

            for pos, c in enumerate(c_objs):
                memberships_out.append({
                    "cluster_code": code,
                    "complaint_db_id": c.id,
                    "membership_score": round(float(member_scores[pos]), 4),
                    "is_representative": pos in rep_local_indices,
                    "is_noise": is_noise,
                })

        noise_count = len(label_to_indices.get(-1, []))
        return {
            "clusters": clusters_out,
            "memberships": memberships_out,
            "embedding_method": emb_method,
            "embedding_note": emb_note,
            "clustering_method": clustering_method,
            "noise_count": noise_count,
            "total_complaints": n,
            "weights": self.weights.as_dict(),
        }
