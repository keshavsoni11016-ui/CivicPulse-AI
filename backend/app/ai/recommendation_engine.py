"""Preventive intervention recommendation engine linked to root-cause hypotheses."""

from __future__ import annotations

from typing import Any, Sequence


def generate_preventive_recommendations(hypotheses: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generate actionable, human-approval-gated preventive recommendations for hypotheses."""
    recommendations: list[dict[str, Any]] = []

    for idx, hyp in enumerate(hypotheses, start=1):
        depts = hyp.get("related_departments", [])
        wards = hyp.get("affected_wards", [])
        ward_label = wards[0] if wards else "Affected Ward"
        domain = hyp.get("infrastructure_domain", "")
        conf = float(hyp.get("confidence_score", 0.5))
        priority = "Critical" if conf >= 0.80 and len(depts) >= 2 else ("High" if conf >= 0.65 else "Medium")

        if "Water Main" in domain:
            title = f"Joint underground water leak & sub-base integrity audit in {ward_label}"
            action = (
                f"Conduct a joint underground water leakage inspection and road-condition assessment in {ward_label} "
                "before carrying out another surface repair. Pause piecemeal pothole patching until valve/pipe integrity is cleared."
            )
            inspection = "Acoustic leak sweep + sub-base core moisture inspection + catch-basin inflow check."
        elif "Culvert" in domain:
            title = f"Coordinated culvert structural repair and upstream waste clearance in {ward_label}"
            action = (
                f"Execute mechanical culvert desilting and structural slab reinforcement paired with upstream solid-waste "
                f"drain-side dumping enforcement in {ward_label}."
            )
            inspection = "Box culvert CCTV structural survey + market waste collection route audit."
        elif "Feeder" in domain:
            title = f"Joint LT feeder load balancing and junction signal UPS retrofit in {ward_label}"
            action = (
                f"Perform joint underground feeder cable insulation testing and install surge-protected backup power "
                f"for traffic signal controllers in {ward_label}."
            )
            inspection = "Feeder pillar thermal/megger check + traffic controller voltage telemetry check."
        elif "Trench" in domain:
            title = f"Utility trench compaction remediation and service-line saddle inspection in {ward_label}"
            action = (
                f"Halt superficial patching along settled trenches in {ward_label}; perform pressure-testing of adjacent "
                "water distribution saddles followed by controlled density backfill and full-lane milling."
            )
            inspection = "Proctor compaction test + potable water turbidity test along trench corridor."
        elif "Sewer" in domain:
            title = f"Emergency sewer-water cross-infiltration isolation & chlorination in {ward_label}"
            action = (
                f"Conduct immediate dye testing of sewer chambers adjacent to low-pressure potable lines in {ward_label}, "
                "replace compromised service joints, and restore positive line pressure."
            )
            inspection = "Joint bacteriological water sampling + manhole dye trace inspection."
        else:
            dept_str = " & ".join(depts) if depts else "Relevant Department"
            title = f"Coordinated preventive field verification for {dept_str} in {ward_label}"
            action = (
                f"Convene a joint field engineering inspection ({dept_str}) in {ward_label} to verify root-cause hypothesis "
                f"{hyp['hypothesis_code']} and schedule durable remediation rather than repetitive spot fixes."
            )
            inspection = hyp.get("suggested_investigation", "Joint on-site technical inspection.")

        recommendations.append({
            "recommendation_code": f"REC-{idx:03d}",
            "hypothesis_code": hyp["hypothesis_code"],
            "title": title,
            "action_description": action,
            "departments_involved": depts,
            "suggested_joint_inspection": inspection,
            "priority": priority,
            "status": "Pending Review",
        })

    return recommendations
