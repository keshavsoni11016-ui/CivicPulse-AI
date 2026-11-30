"""Geographic and temporal proximity analysis with graceful missing-coordinate handling."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Sequence

import numpy as np


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 coordinates."""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def compute_geo_similarity_matrix(
    lats: Sequence[float | None],
    lons: Sequence[float | None],
    wards: Sequence[str],
    decay_km: float = 0.85,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (geo_sim_matrix, valid_coord_pair_mask).

    Records lacking GPS coordinates NEVER receive inflated spatial similarity:
    missing-coordinate pairs receive 0.0 in geo_sim and False in valid_coord_pair_mask,
    while exact-ward fallback is tracked separately at a capped conservative signal (0.20)
    only when needed by downstream explainability.
    """
    n = len(lats)
    sim = np.zeros((n, n), dtype=np.float32)
    valid_mask = np.zeros((n, n), dtype=bool)

    for i in range(n):
        sim[i, i] = 1.0 if (lats[i] is not None and lons[i] is not None) else 0.0
        valid_mask[i, i] = lats[i] is not None and lons[i] is not None
        for j in range(i + 1, n):
            if lats[i] is not None and lons[i] is not None and lats[j] is not None and lons[j] is not None:
                dist = haversine_km(float(lats[i]), float(lons[i]), float(lats[j]), float(lons[j]))
                val = math.exp(-dist / decay_km)
                sim[i, j] = sim[j, i] = float(val)
                valid_mask[i, j] = valid_mask[j, i] = True
            else:
                # Explicitly keep GPS-based similarity at 0.0 so missing coordinates never inflate confidence
                sim[i, j] = sim[j, i] = 0.0
                valid_mask[i, j] = valid_mask[j, i] = False
    return sim, valid_mask


def compute_temporal_similarity_matrix(timestamps: Sequence[datetime], decay_days: float = 14.0) -> np.ndarray:
    """Return pairwise exponential temporal proximity matrix in [0, 1]."""
    n = len(timestamps)
    sim = np.eye(n, dtype=np.float32)
    epochs = np.array([ts.timestamp() for ts in timestamps], dtype=np.float64)
    for i in range(n):
        diff_days = np.abs(epochs[i + 1 :] - epochs[i]) / 86400.0
        vals = np.exp(-diff_days / decay_days).astype(np.float32)
        sim[i, i + 1 :] = vals
        sim[i + 1 :, i] = vals
    return sim


def compute_geo_hotspots(complaints: Sequence[Any]) -> dict[str, Any]:
    """Aggregate spatial hotspots from valid coordinates and ward-level density safely."""
    ward_stats: dict[str, dict[str, Any]] = {}
    valid_points: list[dict[str, Any]] = []
    missing_coord_records: list[dict[str, Any]] = []

    for c in complaints:
        ward = getattr(c, "ward", "Ward Unspecified")
        if ward not in ward_stats:
            ward_stats[ward] = {
                "ward": ward,
                "total_complaints": 0,
                "valid_coord_complaints": 0,
                "missing_coord_complaints": 0,
                "departments": set(),
                "reopened_or_escalated": 0,
                "lats": [],
                "lons": [],
            }
        ws = ward_stats[ward]
        ws["total_complaints"] += 1
        ws["departments"].add(getattr(c, "department_name", "Unknown"))
        if getattr(c, "status", "") in {"Reopened", "Escalated", "Open"}:
            ws["reopened_or_escalated"] += 1

        lat = getattr(c, "latitude", None)
        lon = getattr(c, "longitude", None)
        if lat is not None and lon is not None:
            ws["valid_coord_complaints"] += 1
            ws["lats"].append(float(lat))
            ws["lons"].append(float(lon))
            valid_points.append({
                "id": c.id,
                "complaint_id": c.complaint_id,
                "department": c.department_name,
                "category": c.category,
                "ward": ward,
                "locality": c.locality,
                "latitude": float(lat),
                "longitude": float(lon),
                "status": c.status,
                "priority": c.priority,
                "description": c.description,
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "is_synthetic": bool(c.is_synthetic),
            })
        else:
            ws["missing_coord_complaints"] += 1
            missing_coord_records.append({
                "id": c.id,
                "complaint_id": c.complaint_id,
                "department": c.department_name,
                "ward": ward,
                "locality": c.locality,
                "reason": "GPS coordinates unavailable in source record; ward-level aggregation only.",
            })

    # Grid-based hotspot detection on valid coordinates (~0.0045 deg ~ 500m cells)
    grid_cells: dict[tuple[int, int], list[dict[str, Any]]] = {}
    cell_size = 0.0045
    for pt in valid_points:
        gx = int(math.floor(pt["latitude"] / cell_size))
        gy = int(math.floor(pt["longitude"] / cell_size))
        grid_cells.setdefault((gx, gy), []).append(pt)

    hotspots = []
    for (_gx, _gy), pts in sorted(grid_cells.items(), key=lambda kv: len(kv[1]), reverse=True):
        if len(pts) < 4:
            continue
        depts = sorted({p["department"] for p in pts})
        wards = sorted({p["ward"] for p in pts})
        avg_lat = sum(p["latitude"] for p in pts) / len(pts)
        avg_lon = sum(p["longitude"] for p in pts) / len(pts)
        hotspots.append({
            "hotspot_id": f"HS-{len(hotspots)+1:02d}",
            "ward": wards[0],
            "wards": wards,
            "locality": pts[0].get("locality") or wards[0],
            "centroid_lat": round(avg_lat, 6),
            "centroid_lon": round(avg_lon, 6),
            "complaint_count": len(pts),
            "departments_count": len(depts),
            "departments": depts,
            "is_cross_department": len(depts) > 1,
            "severity": "Critical" if len(pts) >= 20 or len(depts) >= 3 else ("High" if len(pts) >= 10 else "Moderate"),
        })

    ward_density = []
    for ward, ws in sorted(ward_stats.items(), key=lambda kv: kv[1]["total_complaints"], reverse=True):
        c_lat = round(sum(ws["lats"]) / len(ws["lats"]), 6) if ws["lats"] else None
        c_lon = round(sum(ws["lons"]) / len(ws["lons"]), 6) if ws["lons"] else None
        ward_density.append({
            "ward": ward,
            "total_complaints": ws["total_complaints"],
            "valid_coord_complaints": ws["valid_coord_complaints"],
            "missing_coord_complaints": ws["missing_coord_complaints"],
            "departments_involved": sorted(ws["departments"]),
            "unresolved_or_reopened": ws["reopened_or_escalated"],
            "centroid_lat": c_lat,
            "centroid_lon": c_lon,
            "geo_coverage_pct": round((ws["valid_coord_complaints"] / ws["total_complaints"]) * 100, 1) if ws["total_complaints"] else 0.0,
        })

    return {
        "valid_points": valid_points,
        "missing_coord_records": missing_coord_records,
        "hotspots": hotspots,
        "ward_density": ward_density,
    }
