"""Explainable heuristic repeat-complaint risk scoring engine."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Sequence

METHODOLOGY_DISCLAIMER = (
    "Heuristic Risk Score (0-100): Derived from historical frequency, inter-complaint intervals, "
    "unresolved backlog, cross-department overlap, and prior interventions. This is an explainable "
    "operational prioritization score, NOT a scientifically calibrated probability."
)


def compute_recurrence_risks(
    complaints: Sequence[Any],
    interventions: Sequence[Any] | None = None,
    clusters_by_code: dict[str, dict[str, Any]] | None = None,
    hypotheses: Sequence[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Assess ward/locality repeat-complaint risk; outputs 'Insufficient Evidence' when history is sparse."""
    grouped: dict[tuple[str, str], list[Any]] = defaultdict(list)
    for c in complaints:
        loc = c.locality or "General Ward Area"
        grouped[(c.ward, loc)].append(c)

    interventions_by_ward: dict[str, list[Any]] = defaultdict(list)
    for inv in (interventions or []):
        interventions_by_ward[inv.ward].append(inv)

    hyp_by_ward: dict[str, dict[str, Any]] = {}
    for h in (hypotheses or []):
        for w in h.get("affected_wards", []):
            if w not in hyp_by_ward or h["confidence_score"] > hyp_by_ward[w]["confidence_score"]:
                hyp_by_ward[w] = h

    assessments: list[dict[str, Any]] = []
    for (ward, locality), items in grouped.items():
        freq = len(items)
        items_sorted = sorted(items, key=lambda x: x.created_at)
        depts = sorted({c.department_name for c in items})
        unresolved = sum(1 for c in items if c.status in {"Open", "In Progress", "Reopened", "Escalated"})
        reopened = sum(1 for c in items if c.status in {"Reopened", "Escalated"})
        prior_invs = interventions_by_ward.get(ward, [])

        # Require at least 3 historical records and >= 2 days span to avoid fabricating risk from isolated events
        span_days = (
            (items_sorted[-1].created_at - items_sorted[0].created_at).total_seconds() / 86400.0
            if freq >= 2
            else 0.0
        )

        if freq < 3 or span_days < 1.0:
            assessments.append({
                "ward": ward,
                "locality": locality,
                "department_name": depts[0] if len(depts) == 1 else "Multiple Departments",
                "cluster_code": hyp_by_ward.get(ward, {}).get("cluster_code"),
                "hypothesis_code": hyp_by_ward.get(ward, {}).get("hypothesis_code"),
                "risk_level": "Insufficient Evidence",
                "heuristic_score": None,
                "complaint_frequency": freq,
                "mean_interval_days": None,
                "unresolved_count": unresolved,
                "prior_interventions_count": len(prior_invs),
                "cross_dept_count": len(depts),
                "contributing_factors": [
                    {
                        "factor": "Insufficient Historical Sample",
                        "impact": "N/A",
                        "detail": f"Only {freq} complaint(s) recorded across {span_days:.1f} days in {locality}. Minimum 3 records across >=1 day required.",
                    }
                ],
                "methodology_disclaimer": METHODOLOGY_DISCLAIMER,
            })
            continue

        intervals = [
            max(0.1, (items_sorted[k + 1].created_at - items_sorted[k].created_at).total_seconds() / 86400.0)
            for k in range(len(items_sorted) - 1)
        ]
        mean_interval = sum(intervals) / len(intervals)

        # Transparent additive heuristic components (0..100)
        freq_pts = min(30.0, (freq / 45.0) * 30.0)
        interval_pts = min(20.0, max(0.0, (1.0 - min(mean_interval, 14.0) / 14.0) * 20.0))
        unresolved_pts = min(25.0, ((unresolved + reopened * 0.5) / max(1, freq)) * 25.0)
        cross_dept_pts = min(15.0, max(0, len(depts) - 1) * 7.5)
        prior_inv_pts = min(10.0, len(prior_invs) * 5.0) if reopened > 0 else 0.0

        score = round(min(100.0, freq_pts + interval_pts + unresolved_pts + cross_dept_pts + prior_inv_pts), 1)
        risk_level = "High" if score >= 62.0 else ("Medium" if score >= 36.0 else "Low")

        factors = [
            {
                "factor": "Historical Complaint Volume",
                "impact": f"+{freq_pts:.1f} pts",
                "detail": f"{freq} complaints logged in {locality} ({ward}).",
            },
            {
                "factor": "Inter-Complaint Time Compression",
                "impact": f"+{interval_pts:.1f} pts",
                "detail": f"Mean interval between complaints is {mean_interval:.1f} days (shorter intervals increase recurrence pressure).",
            },
            {
                "factor": "Unresolved & Reopened Backlog",
                "impact": f"+{unresolved_pts:.1f} pts",
                "detail": f"{unresolved} unresolved ({reopened} reopened/escalated) out of {freq} total.",
            },
            {
                "factor": "Cross-Department Spillover",
                "impact": f"+{cross_dept_pts:.1f} pts",
                "detail": f"{len(depts)} department(s) affected ({', '.join(depts)}).",
            },
        ]
        if prior_inv_pts > 0:
            factors.append({
                "factor": "Post-Intervention Recurrence Signal",
                "impact": f"+{prior_inv_pts:.1f} pts",
                "detail": f"{len(prior_invs)} prior intervention(s) recorded with continued reopened complaints.",
            })

        assessments.append({
            "ward": ward,
            "locality": locality,
            "department_name": depts[0] if len(depts) == 1 else "Cross-Departmental",
            "cluster_code": hyp_by_ward.get(ward, {}).get("cluster_code"),
            "hypothesis_code": hyp_by_ward.get(ward, {}).get("hypothesis_code"),
            "risk_level": risk_level,
            "heuristic_score": score,
            "complaint_frequency": freq,
            "mean_interval_days": round(mean_interval, 2),
            "unresolved_count": unresolved,
            "prior_interventions_count": len(prior_invs),
            "cross_dept_count": len(depts),
            "contributing_factors": factors,
            "methodology_disclaimer": METHODOLOGY_DISCLAIMER,
        })

    # Sort High -> Medium -> Low -> Insufficient Evidence, then score desc
    order = {"High": 0, "Medium": 1, "Low": 2, "Insufficient Evidence": 3}
    assessments.sort(key=lambda a: (order.get(a["risk_level"], 9), -(a["heuristic_score"] or 0.0)))
    return assessments
