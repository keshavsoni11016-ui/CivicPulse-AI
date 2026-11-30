"""Cross-department complaint pattern and correlation analyzer."""

from __future__ import annotations

from typing import Sequence

import numpy as np

# Plausible physical infrastructure interactions between distinct municipal departments
INTERACTING_DEPT_PAIRS: dict[tuple[str, str], str] = {
    tuple(sorted(("Roads & Highways", "Water Supply"))): "Sub-surface pipe seepage or trenching affecting pavement base",
    tuple(sorted(("Roads & Highways", "Stormwater & Drainage"))): "Drainage overflow or culvert failure eroding carriageway",
    tuple(sorted(("Water Supply", "Stormwater & Drainage"))): "Cross-infiltration or leakage saturating stormwater system",
    tuple(sorted(("Solid Waste & Sanitation", "Stormwater & Drainage"))): "Uncollected solid waste obstructing stormwater inlets",
    tuple(sorted(("Street Lighting & Power", "Traffic & Signals"))): "Shared LT feeder or substation circuit affecting junction assets",
    tuple(sorted(("Street Lighting & Power", "Water Supply"))): "Pipeline moisture affecting underground feeder boxes and poles",
    tuple(sorted(("Roads & Highways", "Traffic & Signals"))): "Surface deterioration or trench bottlenecks disrupting traffic flow",
    tuple(sorted(("Solid Waste & Sanitation", "Water Supply"))): "Sanitation leachate near compromised low-pressure supply lines",
}


def compute_cross_department_signal_matrix(
    departments: Sequence[str],
    wards: Sequence[str],
    geo_sim: np.ndarray,
    geo_valid_mask: np.ndarray,
    temporal_sim: np.ndarray,
) -> np.ndarray:
    """Compute cross-department synergy signal in [0, 1].

    IMPORTANT: Never rewards pairs simply for sharing a department name (same-dept = 0.0).
    Cross-department signal activates ONLY when two complaints come from DIFFERENT departments
    AND exhibit spatial+temporal co-occurrence (using GPS proximity when available, or ward match
    at reduced conservative factor when GPS is missing).
    """
    n = len(departments)
    mat = np.zeros((n, n), dtype=np.float32)

    for i in range(n):
        for j in range(i + 1, n):
            di, dj = departments[i], departments[j]
            if di == dj:
                continue

            pair_key = tuple(sorted((di, dj)))
            domain_prior = 1.0 if pair_key in INTERACTING_DEPT_PAIRS else 0.45

            if geo_valid_mask[i, j]:
                spatial_factor = float(geo_sim[i, j])
            elif wards[i] and wards[i] == wards[j]:
                # Conservative ward-level alignment when GPS coordinates are unavailable
                spatial_factor = 0.35
            else:
                spatial_factor = 0.0

            if spatial_factor < 0.15 or float(temporal_sim[i, j]) < 0.15:
                continue

            score = domain_prior * (0.6 * spatial_factor + 0.4 * float(temporal_sim[i, j]))
            mat[i, j] = mat[j, i] = float(min(1.0, max(0.0, score)))

    return mat


def summarize_cross_department_pairs(complaints: Sequence) -> list[dict]:
    """Aggregate co-occurring department pairs by ward for API and UI exploration."""
    ward_depts: dict[str, dict[str, int]] = {}
    for c in complaints:
        ward_depts.setdefault(c.ward, {})
        ward_depts[c.ward][c.department_name] = ward_depts[c.ward].get(c.department_name, 0) + 1

    pair_summaries = []
    for ward, dept_counts in sorted(ward_depts.items()):
        depts = sorted(dept_counts.keys())
        for idx_a in range(len(depts)):
            for idx_b in range(idx_a + 1, len(depts)):
                da, db = depts[idx_a], depts[idx_b]
                if dept_counts[da] < 3 or dept_counts[db] < 3:
                    continue
                key = tuple(sorted((da, db)))
                plausible_link = INTERACTING_DEPT_PAIRS.get(key, "Spatial-temporal co-occurrence across departments")
                pair_summaries.append({
                    "ward": ward,
                    "department_a": da,
                    "count_a": dept_counts[da],
                    "department_b": db,
                    "count_b": dept_counts[db],
                    "combined_complaints": dept_counts[da] + dept_counts[db],
                    "plausible_mechanism": plausible_link,
                })
    pair_summaries.sort(key=lambda x: x["combined_complaints"], reverse=True)
    return pair_summaries
