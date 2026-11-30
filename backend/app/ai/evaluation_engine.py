"""Model evaluation engine comparing clustering output against synthetic ground_truth.csv."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import pandas as pd
from sklearn.metrics import (
    adjusted_rand_score,
    completeness_score,
    homogeneity_score,
    normalized_mutual_info_score,
)

EVALUATION_DISCLAIMER = (
    "Important Limitation: These metrics (ARI, NMI, Homogeneity, Completeness) measure statistical "
    "agreement between unsupervised clustering assignments and synthetic reference labels in ground_truth.csv. "
    "They do NOT represent verified real-world municipal root-cause accuracy."
)


def evaluate_clustering_against_ground_truth(
    complaints: Sequence[Any],
    membership_by_complaint_db_id: dict[int, int],
    ground_truth_csv_path: str | Path,
) -> dict[str, Any]:
    """Compute ARI, NMI, Homogeneity, Completeness only when valid ground-truth labels exist."""
    path = Path(ground_truth_csv_path)
    if not path.exists():
        return {
            "available": False,
            "reason": f"Ground-truth file not found at {path}.",
            "metrics": None,
            "disclaimer": EVALUATION_DISCLAIMER,
        }

    gt_df = pd.read_csv(path)
    if "complaint_id" not in gt_df.columns or "true_cluster_id" not in gt_df.columns:
        return {
            "available": False,
            "reason": "ground_truth.csv lacks required columns ('complaint_id', 'true_cluster_id').",
            "metrics": None,
            "disclaimer": EVALUATION_DISCLAIMER,
        }

    gt_map = {}
    for _, row in gt_df.iterrows():
        cid = str(row["complaint_id"]).strip()
        try:
            gt_map[cid] = int(row["true_cluster_id"])
        except (TypeError, ValueError):
            continue

    y_true: list[int] = []
    y_pred: list[int] = []
    unmatched = 0
    for c in complaints:
        if c.complaint_id in gt_map and c.id in membership_by_complaint_db_id:
            y_true.append(gt_map[c.complaint_id])
            y_pred.append(int(membership_by_complaint_db_id[c.id]))
        else:
            unmatched += 1

    if len(y_true) < 5:
        return {
            "available": False,
            "reason": "Insufficient matched clustered complaints with ground-truth labels for evaluation.",
            "evaluated_records": len(y_true),
            "metrics": None,
            "disclaimer": EVALUATION_DISCLAIMER,
        }

    ari = float(adjusted_rand_score(y_true, y_pred))
    nmi = float(normalized_mutual_info_score(y_true, y_pred))
    hom = float(homogeneity_score(y_true, y_pred))
    comp = float(completeness_score(y_true, y_pred))

    # Also compute non-noise subset agreement
    non_noise_pairs = [(t, p) for t, p in zip(y_true, y_pred) if t != -1]
    nn_ari = float(adjusted_rand_score([t for t, _ in non_noise_pairs], [p for _, p in non_noise_pairs])) if len(non_noise_pairs) >= 5 else None

    return {
        "available": True,
        "evaluated_records": len(y_true),
        "unmatched_or_unclustered_records": unmatched,
        "true_cluster_count": len({t for t in y_true if t != -1}),
        "predicted_cluster_count": len({p for p in y_pred if p != -1}),
        "predicted_noise_count": sum(1 for p in y_pred if p == -1),
        "metrics": {
            "adjusted_rand_index": round(ari, 4),
            "normalized_mutual_info": round(nmi, 4),
            "homogeneity": round(hom, 4),
            "completeness": round(comp, 4),
            "non_noise_adjusted_rand_index": round(nn_ari, 4) if nn_ari is not None else None,
        },
        "disclaimer": EVALUATION_DISCLAIMER,
    }
