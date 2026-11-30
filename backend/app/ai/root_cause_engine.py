"""Rule-based + NetworkX explainable root-cause hypothesis engine."""

from __future__ import annotations

from collections import Counter
from typing import Any, Sequence

import networkx as nx

# Infrastructure dependency inference rules (kept strictly separate from ML clustering)
INFRASTRUCTURE_RULES = [
    {
        "rule_id": "INFRA-WATER-ROAD-SEEPAGE",
        "required_depts": {"Roads & Highways", "Water Supply"},
        "optional_depts": {"Stormwater & Drainage"},
        "keywords": {"leak", "seep", "water", "pothole", "subsidence", "sinking", "wet", "valve", "waterlogging"},
        "domain": "Sub-Surface Water Main & Pavement Integrity",
        "title_template": "Possible underground water main seepage contributing to road deterioration in {ward}",
        "description_template": (
            "Co-located complaints across {depts} in {ward} ({locality}) show recurring pavement subsidence/potholes "
            "alongside pressurized water leakage or seepage indicators. Sub-base saturation reduces asphalt load-bearing capacity."
        ),
        "investigation": (
            "Conduct a joint acoustic leak-detection survey (Water Supply) and ground-penetrating / core sub-base check "
            "(Roads & Highways) in {ward} before laying another asphalt surface patch."
        ),
        "prior_strength": 0.86,
    },
    {
        "rule_id": "INFRA-CULVERT-DRAIN-WASTE",
        "required_depts": {"Stormwater & Drainage", "Solid Waste & Sanitation"},
        "optional_depts": {"Roads & Highways"},
        "keywords": {"culvert", "drain", "grate", "garbage", "waste", "dump", "overflow", "backflow", "stagnation", "silt"},
        "domain": "Stormwater Culvert & Solid Waste Obstruction",
        "title_template": "Possible solid-waste blockage or structural culvert failure causing drainage backflow in {ward}",
        "description_template": (
            "Complaints across {depts} in {ward} ({locality}) indicate simultaneous stormwater grate/culvert choking "
            "and uncollected solid waste accumulation, driving backflow and carriageway edge erosion."
        ),
        "investigation": (
            "Deploy joint CCTV/desilting inspection of box culverts (Stormwater & Drainage) paired with market/alley "
            "waste-clearance enforcement (Solid Waste & Sanitation) in {ward}."
        ),
        "prior_strength": 0.84,
    },
    {
        "rule_id": "INFRA-FEEDER-POWER-SIGNAL",
        "required_depts": {"Street Lighting & Power", "Traffic & Signals"},
        "optional_depts": set(),
        "keywords": {"feeder", "voltage", "tripping", "signal", "streetlight", "outage", "blackout", "flash", "controller"},
        "domain": "Shared LT Feeder & Junction Power Distribution",
        "title_template": "Possible shared LT feeder or underground cable fault disrupting streetlights and traffic signals in {ward}",
        "description_template": (
            "Simultaneous evening outages and voltage flicker across {depts} in {ward} ({locality}) point toward a "
            "shared low-tension distribution pillar or earthing fault."
        ),
        "investigation": (
            "Perform joint megger insulation testing on feeder pillars (Street Lighting & Power) and UPS/controller "
            "load diagnostics (Traffic & Signals) at {locality} junctions."
        ),
        "prior_strength": 0.85,
    },
    {
        "rule_id": "INFRA-TRENCH-EXCAVATION-DAMAGE",
        "required_depts": {"Roads & Highways", "Water Supply"},
        "optional_depts": {"Traffic & Signals"},
        "keywords": {"trench", "backfill", "excavation", "muddy", "turbid", "contaminated", "rut", "settling", "stripping"},
        "domain": "Utility Trench Backfill Settlement & Service Line Stress",
        "title_template": "Possible uncompacted utility trench settlement damaging water service lines and carriageway in {ward}",
        "description_template": (
            "Longitudinal asphalt settling paired with turbid water and lane bottlenecks in {ward} ({locality}) suggests "
            "inadequate trench compaction stressing adjacent shallow water distribution saddles."
        ),
        "investigation": (
            "Audit excavation restoration permits, test soil compaction density, and inspect shallow distribution joints "
            "jointly between Roads & Highways and Water Supply along {locality}."
        ),
        "prior_strength": 0.83,
    },
    {
        "rule_id": "INFRA-SEWER-WATER-CROSS-CONTAM",
        "required_depts": {"Water Supply", "Stormwater & Drainage"},
        "optional_depts": {"Solid Waste & Sanitation"},
        "keywords": {"contaminated", "sewage", "foul", "odor", "yellowish", "murky", "chamber", "backflow", "leachate"},
        "domain": "Sewer-Potable Cross-Infiltration Hazard",
        "title_template": "Possible sewer/drainage infiltration near low-pressure potable lines in {ward}",
        "description_template": (
            "Reports of foul-smelling or discolored tap water alongside overflowing inspection chambers in {ward} ({locality}) "
            "suggest negative-pressure suction of wastewater into aging water conduits."
        ),
        "investigation": (
            "Urgent joint water-quality bacteriological sampling, pressure logging, and dye-testing of adjacent sewer "
            "chambers (Water Supply + Stormwater & Drainage) in {ward}."
        ),
        "prior_strength": 0.88,
    },
    {
        "rule_id": "INFRA-MEDIAN-MOISTURE-POWER",
        "required_depts": {"Street Lighting & Power", "Water Supply"},
        "optional_depts": set(),
        "keywords": {"pole", "leaning", "tilt", "median", "moisture", "valve", "spraying", "short"},
        "domain": "Median Pipeline Leakage & Lighting Foundation Safety",
        "title_template": "Possible median valve leakage saturating pole foundations and shorting lighting circuits in {ward}",
        "description_template": (
            "Tilting light poles and earth-leakage tripping co-occur with air-valve chamber overflows along {ward} ({locality}), "
            "indicating sub-surface moisture ingress into electrical conduits."
        ),
        "investigation": (
            "Isolate LT median power, repair leaking air-release valve chambers, and inspect pole base earthing jointly."
        ),
        "prior_strength": 0.80,
    },
    {
        "rule_id": "INFRA-TRAFFIC-ROAD-BOTTLENECK",
        "required_depts": {"Traffic & Signals", "Roads & Highways"},
        "optional_depts": set(),
        "keywords": {"congestion", "queue", "pothole", "shoulder", "signage", "crossing", "bottleneck", "sync"},
        "domain": "Junction Geometry & Surface Bottleneck",
        "title_template": "Possible junction surface degradation amplifying signal queue bottlenecks in {ward}",
        "description_template": (
            "Stop-line potholes and broken turning shoulders coincide with recurring congestion complaints in {ward} ({locality}), "
            "reducing intersection discharge capacity."
        ),
        "investigation": (
            "Conduct peak-hour discharge audit (Traffic & Signals) with full-depth intersection resurfacing (Roads & Highways)."
        ),
        "prior_strength": 0.76,
    },
    {
        "rule_id": "INFRA-FOOTPATH-DRAIN-ENCROACHMENT",
        "required_depts": {"Roads & Highways", "Stormwater & Drainage"},
        "optional_depts": set(),
        "keywords": {"footpath", "slab", "paver", "crushed", "cover", "drain", "trench", "stagnant"},
        "domain": "Pedestrian Slab & Side-Drain Structural Collapse",
        "title_template": "Possible damaged footpath slabs obstructing roadside stormwater drains in {ward}",
        "description_template": (
            "Crushed precast walkway covers in {ward} ({locality}) appear to be collapsing into open side drains, "
            "simultaneously creating pedestrian hazards and choking runoff."
        ),
        "investigation": (
            "Joint structural inspection of drain-cover load ratings and pedestrian corridor clearing in {ward}."
        ),
        "prior_strength": 0.77,
    },
]


def _build_networkx_graph(
    cluster: dict[str, Any],
    members: Sequence[Any],
    rep_ids: set[int],
    hypothesis_code: str,
    hypothesis_title: str,
    infra_domain: str,
    rule_reason: str,
) -> dict[str, Any]:
    """Build a NetworkX DiGraph connecting cluster, departments, complaints, infra issue, and hypothesis."""
    graph = nx.DiGraph()

    hyp_node = f"HYP:{hypothesis_code}"
    clu_node = f"CLU:{cluster['cluster_code']}"
    infra_node = f"INFRA:{infra_domain}"

    graph.add_node(hyp_node, label=hypothesis_title[:68] + ("..." if len(hypothesis_title) > 68 else ""), node_type="hypothesis")
    graph.add_node(clu_node, label=f"{cluster['cluster_code']} ({cluster['complaint_count']} cases)", node_type="cluster")
    graph.add_node(infra_node, label=infra_domain, node_type="infrastructure_issue")

    graph.add_edge(clu_node, infra_node, reason=rule_reason, relation="SUGGESTS_INFRASTRUCTURE_LINK", weight=0.85)
    graph.add_edge(infra_node, hyp_node, reason="Rule-based civic dependency inference (requires human check)", relation="SUPPORTS_HYPOTHESIS", weight=0.90)

    for dept in cluster["departments_involved"]:
        d_node = f"DEPT:{dept}"
        cnt = sum(1 for m in members if m.department_name == dept)
        graph.add_node(d_node, label=f"{dept} ({cnt})", node_type="department")
        graph.add_edge(d_node, clu_node, reason=f"{cnt} co-occurring complaints routed to {dept}", relation="INVOLVED_IN_CLUSTER", weight=round(cnt / max(1, len(members)), 2))

    # Add up to 6 representative/diverse complaints so the interactive graph stays readable
    selected_members = [m for m in members if m.id in rep_ids]
    if len(selected_members) < 5:
        seen = {m.id for m in selected_members}
        for m in members:
            if m.id not in seen:
                selected_members.append(m)
                seen.add(m.id)
            if len(selected_members) >= 6:
                break

    for m in selected_members[:6]:
        c_node = f"CMP:{m.complaint_id}"
        short_desc = (m.description[:52] + "...") if len(m.description) > 52 else m.description
        graph.add_node(c_node, label=f"{m.complaint_id}: {short_desc}", node_type="complaint", department=m.department_name, ward=m.ward)
        graph.add_edge(c_node, f"DEPT:{m.department_name}", reason=f"Categorized as {m.category}", relation="REPORTED_TO", weight=1.0)
        graph.add_edge(c_node, clu_node, reason=f"Multi-signal cluster match in {m.ward}", relation="MEMBER_OF", weight=0.8)

    nodes = [{"id": nid, **attrs} for nid, attrs in graph.nodes(data=True)]
    edges = [{"source": u, "target": v, **attrs} for u, v, attrs in graph.edges(data=True)]
    return {
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "node_count": graph.number_of_nodes(),
            "edge_count": graph.number_of_edges(),
            "density": round(nx.density(graph), 4),
        },
    }


def generate_root_cause_hypotheses(
    clustering_result: dict[str, Any],
    complaint_by_db_id: dict[int, Any],
) -> list[dict[str, Any]]:
    """Generate explainable root-cause hypotheses with evidence and limitations for non-noise clusters."""
    hypotheses: list[dict[str, Any]] = []
    rep_lookup = {m["complaint_db_id"] for m in clustering_result.get("memberships", []) if m.get("is_representative")}

    real_clusters = [c for c in clustering_result.get("clusters", []) if not c.get("is_noise_bucket")]
    for idx, cluster in enumerate(real_clusters, start=1):
        members = [complaint_by_db_id[mid] for mid in cluster["member_complaint_db_ids"] if mid in complaint_by_db_id]
        if not members:
            continue

        dept_set = set(cluster["departments_involved"])
        top_ward = cluster["affected_wards"][0] if cluster["affected_wards"] else "Multiple Wards"
        loc_counts = Counter(m.locality for m in members if m.locality)
        top_loc = loc_counts.most_common(1)[0][0] if loc_counts else top_ward

        corpus_tokens = set()
        for m in members:
            corpus_tokens.update((m.cleaned_description or m.description.lower()).split())

        # Score each domain rule
        best_rule = None
        best_score = -1.0
        best_matched_kw: list[str] = []
        for rule in INFRASTRUCTURE_RULES:
            if not rule["required_depts"].issubset(dept_set):
                continue
            matched_kw = sorted(kw for kw in rule["keywords"] if any(kw in tok for tok in corpus_tokens))
            kw_ratio = len(matched_kw) / max(1, len(rule["keywords"]))
            opt_bonus = 0.1 * len(rule["optional_depts"] & dept_set)
            score = rule["prior_strength"] * (0.55 + 0.45 * kw_ratio) + opt_bonus
            if score > best_score:
                best_score = score
                best_rule = rule
                best_matched_kw = matched_kw

        depts_str = ", ".join(cluster["departments_involved"])
        hyp_code = f"RC-HYP-{idx:03d}"

        if best_rule is not None:
            title = best_rule["title_template"].format(ward=top_ward, locality=top_loc)
            description = best_rule["description_template"].format(depts=depts_str, ward=top_ward, locality=top_loc)
            infra_domain = best_rule["domain"]
            investigation = best_rule["investigation"].format(ward=top_ward, locality=top_loc)
            rule_reason = f"Rule {best_rule['rule_id']} matched departments ({depts_str}) + signals ({', '.join(best_matched_kw[:5])})"
            rule_strength = min(0.92, round(best_score, 3))
        else:
            # Generic single-dept or non-rule cluster hypothesis (transparently labeled)
            dom_cat = cluster["dominant_category"]
            if len(dept_set) == 1:
                title = f"Possible localized infrastructure or valve/asset fault driving repeated {dom_cat} complaints in {top_ward}"
                description = (
                    f"{len(members)} complaints within {cluster['departments_involved'][0]} cluster around {top_loc} ({top_ward}), "
                    f"indicating a persistent local asset or maintenance defect rather than cross-departmental spillover."
                )
                infra_domain = f"Single-Department Recurring Asset Issue ({dom_cat})"
                investigation = f"Conduct field engineering audit of {dom_cat} assets along {top_loc} ({top_ward}) and review previous repair quality."
                rule_reason = "Recurring single-department spatial-temporal cluster without multi-department rule match"
                rule_strength = 0.68
            else:
                title = f"Possible shared corridor stress across {depts_str} in {top_ward}"
                description = (
                    f"{len(members)} complaints across {depts_str} overlap in {top_ward} ({top_loc}). "
                    "No predefined physical dependency rule dominated; field verification is needed to confirm whether a single root asset is responsible."
                )
                infra_domain = "Multi-Department Spatial-Temporal Overlap"
                investigation = f"Hold a joint ward-level scoping inspection with {depts_str} along {top_loc}."
                rule_reason = "Cross-department spatial-temporal overlap requiring field confirmation"
                rule_strength = 0.64

        # Compute transparent evidence & contradictory/missing evidence
        missing_coords = sum(1 for m in members if m.coords_missing)
        reopened_cnt = sum(1 for m in members if m.status in {"Reopened", "Escalated"})
        resolved_cnt = sum(1 for m in members if m.status == "Resolved")
        t_start = cluster["time_range_start"]
        t_end = cluster["time_range_end"]
        span_days = round((t_end - t_start).total_seconds() / 86400.0, 1) if (t_start and t_end) else 0.0

        geo_evidence = (
            f"{len(members) - missing_coords}/{len(members)} complaints carry GPS coordinates centered near "
            f"({cluster['centroid_lat']}, {cluster['centroid_lon']}) in {top_ward} ({top_loc})."
            if cluster["centroid_lat"] is not None
            else f"GPS coordinates unavailable; spatial link inferred cautiously at ward level ({top_ward})."
        )
        temporal_evidence = (
            f"Complaints span {span_days} days ({t_start.date().isoformat()} to {t_end.date().isoformat()}) "
            f"with recurrence rate {cluster['recurrence_frequency']} events/week-equivalent and {reopened_cnt} reopened/escalated tickets."
            if (t_start and t_end)
            else "Timestamps incomplete."
        )

        supporting_signals = [
            f"Semantic similarity: mean intra-cluster score {cluster['avg_semantic_similarity']:.2f} ({cluster['embedding_method']}).",
            f"Department coverage: {len(dept_set)} department(s) involved ({depts_str}).",
            f"Recurrence indicator: {reopened_cnt} reopened/escalated complaints out of {len(members)}.",
        ]
        if best_rule and best_matched_kw:
            supporting_signals.append(f"Domain signal terms matched: {', '.join(best_matched_kw[:6])}.")

        contradictions: list[str] = []
        if missing_coords > 0:
            contradictions.append(f"{missing_coords} of {len(members)} supporting complaint(s) lack GPS coordinates; exact street-level proximity cannot be verified for those records.")
        if len(dept_set) == 1:
            contradictions.append("Only one department is represented; no cross-department corroborating failure was observed.")
        if resolved_cnt > len(members) * 0.45:
            contradictions.append(f"{resolved_cnt} complaints are already marked Resolved, which may indicate partial remediation or distinct past incidents.")
        if len(cluster["affected_wards"]) > 1:
            contradictions.append(f"Complaints span {len(cluster['affected_wards'])} wards ({', '.join(cluster['affected_wards'])}), which could represent adjacent spillover or separate issues.")
        if not contradictions:
            contradictions.append("Statistical and rule-based correlation only; physical underground/field inspection is still required to confirm causality.")

        # Confidence calibration (penalize missing GPS or single-dept; never reach 1.0)
        gps_coverage = (len(members) - missing_coords) / max(1, len(members))
        dept_factor = 1.0 if len(dept_set) >= 2 else 0.78
        size_factor = min(1.0, len(members) / 25.0)
        raw_conf = (
            0.35 * cluster["avg_semantic_similarity"]
            + 0.25 * rule_strength
            + 0.20 * gps_coverage
            + 0.20 * size_factor
        ) * dept_factor
        confidence_score = round(min(0.93, max(0.32, raw_conf)), 3)
        conf_label = "High" if confidence_score >= 0.75 else ("Medium" if confidence_score >= 0.55 else "Low")

        evidence_records = [
            {
                "evidence_type": "semantic",
                "summary": f"Intra-cluster semantic similarity averaged {cluster['avg_semantic_similarity']:.2f} via {cluster['embedding_method']}.",
                "weight": 0.40,
                "strength": round(cluster["avg_semantic_similarity"], 3),
                "metadata_json": {"embedding_method": cluster["embedding_method"]},
            },
            {
                "evidence_type": "geographic",
                "summary": geo_evidence,
                "weight": 0.25,
                "strength": round(gps_coverage, 3),
                "metadata_json": {"valid_gps": len(members) - missing_coords, "missing_gps": missing_coords},
            },
            {
                "evidence_type": "temporal",
                "summary": temporal_evidence,
                "weight": 0.15,
                "strength": round(min(1.0, cluster["recurrence_frequency"] / 8.0), 3),
                "metadata_json": {"span_days": span_days, "reopened_or_escalated": reopened_cnt},
            },
            {
                "evidence_type": "cross_department",
                "summary": f"{len(dept_set)} department(s) co-occurring: {depts_str}.",
                "weight": 0.20,
                "strength": 0.9 if len(dept_set) >= 2 else 0.25,
                "metadata_json": {"departments": cluster["departments_involved"]},
            },
            {
                "evidence_type": "rule_inference",
                "summary": rule_reason,
                "weight": 0.0,
                "strength": rule_strength,
                "metadata_json": {"rule_id": best_rule["rule_id"] if best_rule else "GENERIC"},
            },
        ]

        graph_payload = _build_networkx_graph(
            cluster=cluster,
            members=members,
            rep_ids=rep_lookup,
            hypothesis_code=hyp_code,
            hypothesis_title=title,
            infra_domain=infra_domain,
            rule_reason=rule_reason,
        )

        hypotheses.append({
            "hypothesis_code": hyp_code,
            "cluster_code": cluster["cluster_code"],
            "title": title,
            "description": description,
            "infrastructure_domain": infra_domain,
            "related_departments": cluster["departments_involved"],
            "affected_wards": cluster["affected_wards"],
            "supporting_complaint_ids": [m.complaint_id for m in members],
            "geographic_evidence": geo_evidence,
            "temporal_evidence": temporal_evidence,
            "supporting_signals": supporting_signals,
            "contradictory_or_missing_evidence": contradictions,
            "confidence_score": confidence_score,
            "confidence_label": conf_label,
            "suggested_investigation": investigation,
            "verification_status": "Hypothesis - Requires Verification",
            "graph_payload": graph_payload,
            "evidence_records": evidence_records,
        })

    hypotheses.sort(key=lambda h: h["confidence_score"], reverse=True)
    return hypotheses
