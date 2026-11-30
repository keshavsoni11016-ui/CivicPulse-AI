"""Module 1: Synthetic Urban Crisis Dataset Generator for CivicPulse AI.

Generates 500 synthetic municipal complaints (output/complaints.csv) and
reference evaluation labels (output/ground_truth.csv). All records are
explicitly flagged as synthetic demo data.
"""

from __future__ import annotations

import csv
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 20261130
TOTAL_COMPLAINTS = 500

# Municipal ward centers (synthetic city grid modeled around realistic urban coordinates)
WARDS = [
    ("Ward 01 - Shivaji Nagar", 18.5308, 73.8475, ["JM Road", "Ghole Road", "Fergusson College Rd"]),
    ("Ward 02 - Kothrud Central", 18.5074, 73.8077, ["Paud Road", "Karve Statue", "DP Road"]),
    ("Ward 03 - Aundh Sector", 18.5580, 73.8075, ["ITI Road", "Parihar Chowk", "Bremen Chowk"]),
    ("Ward 04 - Baner Corridor", 18.5590, 73.7868, ["Baner High St", "Pancard Club Rd", "Balewadi Phata"]),
    ("Ward 05 - Hadapsar East", 18.5089, 73.9260, ["Magarpatta Rd", "Solapur Hwy", "Gadital"]),
    ("Ward 06 - Viman Nagar", 18.5679, 73.9143, ["Datta Mandir Chowk", "Symbiosis Rd", "Clover Park"]),
    ("Ward 07 - Bibwewadi", 18.4772, 73.8647, ["Swami Vivekananda Rd", "Upper Depot", "Market Yard Link"]),
    ("Ward 08 - Kasba Old City", 18.5236, 73.8586, ["Laxmi Road", "Shaniwar Peth", "Kelkar Road"]),
    ("Ward 09 - Wakad West", 18.5987, 73.7688, ["Datta Mandir Rd", "Hinjewadi Bridge", "Mankar Chowk"]),
    ("Ward 10 - Kharadi IT Zone", 18.5515, 73.9348, ["EON Free Zone Rd", "Bypass Junction", "Tulaja Bhavani Rd"]),
    ("Ward 11 - Sinhagad Rd", 18.4841, 73.8226, ["Rajaram Bridge", "Hingne Khurd", "Manik Baug"]),
    ("Ward 12 - Koregaon Park", 18.5362, 73.8940, ["North Main Rd", "Lane 5", "Bund Garden Link"]),
]

DEPARTMENTS = {
    "Roads & Highways": ["Pothole & Surface Cave-In", "Asphalt Stripping", "Road Subsidence", "Footpath Collapse"],
    "Water Supply": ["Underground Pipeline Leak", "Low Water Pressure", "Contaminated Tap Water", "Valve Chamber Overflow"],
    "Stormwater & Drainage": ["Blocked Storm Drain", "Roadside Waterlogging", "Culvert Collapse", "Sewer Backflow"],
    "Street Lighting & Power": ["Streetlight Cluster Outage", "Voltage Flicker & Tripping", "Exposed Feeder Pillar", "Pole Tilt"],
    "Solid Waste & Sanitation": ["Uncollected Garbage Pile", "Overflowing Transfer Bin", "Drain-Side Dumping", "Leachate Runoff"],
    "Traffic & Signals": ["Signal Controller Failure", "Junction Congestion", "Damaged Road Signage", "Crosswalk Fade"],
}

CHANNELS = ["Mobile App", "Helpline 1916", "Web Portal", "Ward Office"]
STATUSES = ["Open", "In Progress", "Resolved", "Reopened", "Escalated"]

# 10 planted crisis scenarios representing cross-departmental & recurring infrastructure failures
CRISIS_CLUSTERS = [
    {
        "cluster_id": 0,
        "code": "RC-WATER-MAIN-SUBSIDENCE",
        "label": "Pressurized water main seepage undermining road sub-base and flooding drains",
        "ward_idx": 0,
        "locality_idx": 0,
        "start_day": 10,
        "span_days": 38,
        "count": 52,
        "cross_dept": True,
        "risk": "High",
        "templates": [
            ("Roads & Highways", "Road Subsidence", [
                "Deep asphalt depression reappearing near {loc} even after last month's cold-mix patch.",
                "Fresh crater and sinking pavement slab outside bus stop on {loc}; heavy vehicles jolting.",
                "Repeated potholes breaking open on {loc} stretch; base gravel feels wet underneath.",
                "Road surface cracking and caving inward along {loc} lane despite two prior repairs.",
            ]),
            ("Water Supply", "Underground Pipeline Leak", [
                "Continuous clear water seeping through tarmac joints along {loc} near feeder valve.",
                "Sudden drop in morning water supply pressure for apartments on {loc} with wet road edges.",
                "Hissing sound from underground supply chamber and damp soil beside {loc} curb.",
                "Valve pit overflowing onto {loc} carriageway during supply hours.",
            ]),
            ("Stormwater & Drainage", "Roadside Waterlogging", [
                "Standing water pooling in road depression on {loc} even without rainfall.",
                "Catch-basin near {loc} constantly filled with silt and clean runoff water.",
                "Gutter line along {loc} backing up because continuous seepage overwhelms gradient.",
            ]),
        ],
    },
    {
        "cluster_id": 1,
        "code": "RC-CULVERT-MONSOON-COLLAPSE",
        "label": "Structural culvert blockage causing upstream sewage backflow and road washout",
        "ward_idx": 4,
        "locality_idx": 1,
        "start_day": 22,
        "span_days": 35,
        "count": 48,
        "cross_dept": True,
        "risk": "High",
        "templates": [
            ("Stormwater & Drainage", "Culvert Collapse", [
                "Box culvert slab near {loc} partially collapsed, choking stormwater passage.",
                "Foul water erupting from manhole chambers along {loc} during evening peak flow.",
                "Drainage trench beside {loc} overflowing across both traffic lanes.",
            ]),
            ("Solid Waste & Sanitation", "Drain-Side Dumping", [
                "Plastic sacks and market waste washed into open nullah mouth at {loc}.",
                "Silt and solid refuse piled near {loc} drain grate, worsening stagnation.",
                "Foul odor and garbage accumulation around clogged stormwater inlet at {loc}.",
            ]),
            ("Roads & Highways", "Pothole & Surface Cave-In", [
                "Edge of carriageway near {loc} culvert eroded away by overflowing drain water.",
                "Multiple deep potholes formed along {loc} approach after drain backflow.",
            ]),
        ],
    },
    {
        "cluster_id": 2,
        "code": "RC-FEEDER-SUBSTATION-FAULT",
        "label": "Faulty underground LT feeder cable causing simultaneous streetlight and traffic signal outages",
        "ward_idx": 9,
        "locality_idx": 0,
        "start_day": 30,
        "span_days": 28,
        "count": 44,
        "cross_dept": True,
        "risk": "High",
        "templates": [
            ("Street Lighting & Power", "Voltage Flicker & Tripping", [
                "Entire row of 18 LED streetlamps dark along {loc} after feeder pillar sparked.",
                "Intermittent blackout and voltage fluctuation on {loc} poles every night after 8 PM.",
                "Distribution box near {loc} humming loudly and tripping repeatedly.",
            ]),
            ("Traffic & Signals", "Signal Controller Failure", [
                "Main intersection traffic signal at {loc} flashing amber or completely dead during rush hour.",
                "Pedestrian signal controller losing power alongside dark streetlights on {loc}.",
                "Repeated signal outage at {loc} junction creating severe evening gridlock.",
            ]),
        ],
    },
    {
        "cluster_id": 3,
        "code": "RC-UTILITY-TRENCH-SETTLEMENT",
        "label": "Poorly compacted fiber/pipeline trench backfill causing repeated road and water line damage",
        "ward_idx": 3,
        "locality_idx": 0,
        "start_day": 5,
        "span_days": 45,
        "count": 46,
        "cross_dept": True,
        "risk": "High",
        "templates": [
            ("Roads & Highways", "Asphalt Stripping", [
                "Longitudinal trench cut along {loc} has sunk 4 inches creating a dangerous rut for two-wheelers.",
                "Backfilled utility cut on {loc} breaking apart again within weeks of resurfacing.",
                "Loose gravel and sinking strip running 150 meters along {loc} left lane.",
            ]),
            ("Water Supply", "Contaminated Tap Water", [
                "Muddy and turbid drinking water in buildings on {loc} since trench digging nearby.",
                "Suspected cross-contamination in service line along {loc} where road trench settled.",
                "Broken distribution saddle near {loc} excavation causing muddy supply.",
            ]),
            ("Traffic & Signals", "Junction Congestion", [
                "Single-lane bottleneck on {loc} due to sunken utility trench forcing traffic onto shoulder.",
                "Vehicles swerving into oncoming lane to avoid collapsed trench strip on {loc}.",
            ]),
        ],
    },
    {
        "cluster_id": 4,
        "code": "RC-OLD-CITY-SEWER-INFILTRATION",
        "label": "Aging brick sewer infiltration contaminating low-pressure potable lines in heritage lanes",
        "ward_idx": 7,
        "locality_idx": 0,
        "start_day": 15,
        "span_days": 50,
        "count": 45,
        "cross_dept": True,
        "risk": "High",
        "templates": [
            ("Water Supply", "Contaminated Tap Water", [
                "Foul-smelling yellowish tap water reported across several houses on {loc}.",
                "Residents on {loc} complaining of sewage odor in morning water supply.",
                "Low pressure followed by murky water in {loc} heritage lane taps.",
            ]),
            ("Stormwater & Drainage", "Sewer Backflow", [
                "Inspection chamber on {loc} backing up and leaking dark wastewater into soil.",
                "Old drainage line blocked under {loc} causing basement seepage.",
            ]),
            ("Solid Waste & Sanitation", "Leachate Runoff", [
                "Stagnant wastewater mixing with bin leachate outside {loc} alley.",
                "Unpleasant sanitation buildup near overflowing chamber on {loc}.",
            ]),
        ],
    },
    {
        "cluster_id": 5,
        "code": "RC-MARKET-WASTE-CLOGGING",
        "label": "Missed commercial waste pickup clogging arterial stormwater inlets",
        "ward_idx": 6,
        "locality_idx": 2,
        "start_day": 40,
        "span_days": 30,
        "count": 40,
        "cross_dept": True,
        "risk": "Medium",
        "templates": [
            ("Solid Waste & Sanitation", "Overflowing Transfer Bin", [
                "Commercial vegetable market bin at {loc} overflowing onto roadway for third day.",
                "Missed compactor pickup near {loc} causing rotting organic waste mounds.",
                "Waste spilling from broken container into adjacent storm grate on {loc}.",
            ]),
            ("Stormwater & Drainage", "Blocked Storm Drain", [
                "Stormwater grates along {loc} completely choked with organic market debris.",
                "Knee-deep water stagnation after brief shower at {loc} because inlets are packed with trash.",
            ]),
        ],
    },
    {
        "cluster_id": 6,
        "code": "RC-HIGHWAY-POLE-MOISTURE",
        "label": "Waterlogged median soil tilting poles and shorting underground lighting cables",
        "ward_idx": 8,
        "locality_idx": 1,
        "start_day": 35,
        "span_days": 32,
        "count": 38,
        "cross_dept": True,
        "risk": "Medium",
        "templates": [
            ("Street Lighting & Power", "Pole Tilt", [
                "Streetlight pole #14 on {loc} median leaning dangerously over traffic lane.",
                "Water seepage inside base plate of poles on {loc} causing earth-leakage tripping.",
                "Dark median stretch near {loc} after rainwater entered junction box.",
            ]),
            ("Water Supply", "Valve Chamber Overflow", [
                "Air-release valve on median pipeline at {loc} spraying water continuously.",
                "Leaking main chamber soaking median foundation along {loc}.",
            ]),
        ],
    },
    {
        "cluster_id": 7,
        "code": "RC-TECH-PARK-CONGESTION-SIGNAGE",
        "label": "Faded markings, broken signals, and shoulder potholes causing severe peak bottlenecks",
        "ward_idx": 2,
        "locality_idx": 1,
        "start_day": 50,
        "span_days": 25,
        "count": 40,
        "cross_dept": True,
        "risk": "Medium",
        "templates": [
            ("Traffic & Signals", "Junction Congestion", [
                "Signal timing out of sync at {loc} causing 25-minute queue toward flyover.",
                "Missing turn signage and faded zebra crossing at {loc} causing chaotic merging.",
            ]),
            ("Roads & Highways", "Pothole & Surface Cave-In", [
                "Deep cluster of potholes right before stop line at {loc} slowing all buses.",
                "Broken road shoulder at {loc} turning radius forcing vehicles to stall.",
            ]),
        ],
    },
    {
        "cluster_id": 8,
        "code": "RC-VALVE-PRESSURE-DROP",
        "label": "Localized distribution valve failure causing chronic low water pressure in ward high-rises",
        "ward_idx": 1,
        "locality_idx": 0,
        "start_day": 18,
        "span_days": 40,
        "count": 42,
        "cross_dept": False,
        "risk": "High",
        "templates": [
            ("Water Supply", "Low Water Pressure", [
                "Tap pressure barely reaching ground floor tanks across {loc} societies for 10 days.",
                "Morning supply cut short after 20 minutes along {loc} tail-end lane.",
                "Air locks and trickle flow in {loc} water lines despite full reservoir schedules.",
                "Suspected jammed sluice valve near {loc} junction starving downstream blocks.",
            ]),
        ],
    },
    {
        "cluster_id": 9,
        "code": "RC-FOOTPATH-ENCROACHMENT-DAMAGE",
        "label": "Heavy vehicle parking cracking storm drain covers and pedestrian slabs",
        "ward_idx": 11,
        "locality_idx": 0,
        "start_day": 45,
        "span_days": 30,
        "count": 40,
        "cross_dept": True,
        "risk": "Medium",
        "templates": [
            ("Roads & Highways", "Footpath Collapse", [
                "Precast footpath pavers along {loc} crushed into open drain trench.",
                "Pedestrian slab broken near {loc} restaurant row creating trip hazard.",
            ]),
            ("Stormwater & Drainage", "Blocked Storm Drain", [
                "Broken concrete slab pieces fell into side drain along {loc}, blocking flow.",
                "Silt trap cover damaged on {loc} causing stagnant pools on walkway.",
            ]),
        ],
    },
]

NOISE_TEMPLATES = [
    ("Roads & Highways", "Pothole & Surface Cave-In", "Isolated pothole near residential gate on {loc}; needs cold patch."),
    ("Water Supply", "Low Water Pressure", "Single building overhead tank valve issue reported on {loc}."),
    ("Stormwater & Drainage", "Blocked Storm Drain", "Fallen tree leaves partially covering one drain grate on {loc}."),
    ("Street Lighting & Power", "Streetlight Cluster Outage", "Two corner lamps flickering outside park entrance on {loc}."),
    ("Solid Waste & Sanitation", "Uncollected Garbage Pile", "Garden trimmings left beside pickup point on {loc}."),
    ("Traffic & Signals", "Damaged Road Signage", "Bent speed limit board near school zone on {loc}."),
]


def jitter_coord(lat: float, lon: float, radius_km: float, rng: random.Random) -> tuple[float, float]:
    angle = rng.uniform(0, 2 * math.pi)
    dist = rng.uniform(0, radius_km)
    dlat = (dist * math.cos(angle)) / 111.0
    dlon = (dist * math.sin(angle)) / (111.0 * math.cos(math.radians(lat)))
    return round(lat + dlat, 6), round(lon + dlon, 6)


def generate_dataset(output_dir: Path | None = None) -> tuple[Path, Path]:
    rng = random.Random(SEED)
    base_dir = output_dir or (Path(__file__).resolve().parent.parent / "output")
    base_dir.mkdir(parents=True, exist_ok=True)

    complaints_path = base_dir / "complaints.csv"
    ground_truth_path = base_dir / "ground_truth.csv"

    base_date = datetime(2026, 8, 15, 8, 0, 0)
    records = []
    truth_rows = []
    idx_counter = 1

    # Generate clustered complaints
    for spec in CRISIS_CLUSTERS:
        ward_name, w_lat, w_lon, locs = WARDS[spec["ward_idx"]]
        loc_name = locs[spec["locality_idx"] % len(locs)]
        # Offset center slightly for locality
        c_lat, c_lon = jitter_coord(w_lat, w_lon, 0.45, rng)

        for i in range(spec["count"]):
            dept, cat, texts = rng.choice(spec["templates"])
            desc_template = rng.choice(texts)
            landmark_tag = rng.choice(["near junction", "opp. dispensary", "phase 2 block", "beside transformer", "lane corner"])
            description = f"{desc_template.format(loc=loc_name)} ({landmark_tag})."

            day_offset = rng.uniform(spec["start_day"], spec["start_day"] + spec["span_days"])
            created_dt = base_date + timedelta(days=day_offset, hours=rng.randint(0, 14), minutes=rng.randint(0, 59))

            # ~5% missing coordinates to test graceful degradation
            if rng.random() < 0.05:
                lat_val, lon_val = "", ""
            else:
                lat_j, lon_j = jitter_coord(c_lat, c_lon, 0.38, rng)
                lat_val, lon_val = f"{lat_j:.6f}", f"{lon_j:.6f}"

            status = rng.choices(STATUSES, weights=[0.30, 0.20, 0.22, 0.18, 0.10], k=1)[0]
            priority = rng.choices(["High", "Critical", "Medium", "Low"], weights=[0.42, 0.23, 0.28, 0.07], k=1)[0]
            res_days = rng.randint(3, 19) if status == "Resolved" else ""
            rating = rng.choices([1, 2, 3, 4], weights=[0.35, 0.35, 0.20, 0.10], k=1)[0] if status in ("Resolved", "Reopened") else ""

            cid = f"CMP-2026-{idx_counter:04d}"
            records.append({
                "complaint_id": cid,
                "created_at": created_dt.isoformat(),
                "department": dept,
                "category": cat,
                "ward": ward_name,
                "locality": loc_name,
                "latitude": lat_val,
                "longitude": lon_val,
                "description": description,
                "status": status,
                "priority": priority,
                "reported_channel": rng.choice(CHANNELS),
                "citizen_feedback_rating": rating,
                "resolution_days": res_days,
                "is_synthetic": "true",
            })
            truth_rows.append({
                "complaint_id": cid,
                "true_cluster_id": spec["cluster_id"],
                "true_root_cause_code": spec["code"],
                "true_root_cause_label": spec["label"],
                "is_cross_department": str(spec["cross_dept"]).lower(),
                "expected_recurrence_risk": spec["risk"],
            })
            idx_counter += 1

    # Generate remaining isolated/noise complaints up to TOTAL_COMPLAINTS (500)
    noise_count = TOTAL_COMPLAINTS - len(records)
    for _ in range(noise_count):
        ward_name, w_lat, w_lon, locs = rng.choice(WARDS)
        loc_name = rng.choice(locs)
        dept, cat, tmpl = rng.choice(NOISE_TEMPLATES)
        description = tmpl.format(loc=loc_name)
        created_dt = base_date + timedelta(days=rng.uniform(0, 88), hours=rng.randint(0, 14), minutes=rng.randint(0, 59))

        if rng.random() < 0.06:
            lat_val, lon_val = "", ""
        else:
            lat_j, lon_j = jitter_coord(w_lat, w_lon, 1.4, rng)
            lat_val, lon_val = f"{lat_j:.6f}", f"{lon_j:.6f}"

        status = rng.choices(STATUSES, weights=[0.22, 0.18, 0.50, 0.05, 0.05], k=1)[0]
        priority = rng.choices(["Low", "Medium", "High"], weights=[0.45, 0.40, 0.15], k=1)[0]
        res_days = rng.randint(1, 8) if status == "Resolved" else ""
        rating = rng.choices([3, 4, 5], weights=[0.25, 0.45, 0.30], k=1)[0] if status == "Resolved" else ""

        cid = f"CMP-2026-{idx_counter:04d}"
        records.append({
            "complaint_id": cid,
            "created_at": created_dt.isoformat(),
            "department": dept,
            "category": cat,
            "ward": ward_name,
            "locality": loc_name,
            "latitude": lat_val,
            "longitude": lon_val,
            "description": description,
            "status": status,
            "priority": priority,
            "reported_channel": rng.choice(CHANNELS),
            "citizen_feedback_rating": rating,
            "resolution_days": res_days,
            "is_synthetic": "true",
        })
        truth_rows.append({
            "complaint_id": cid,
            "true_cluster_id": -1,
            "true_root_cause_code": "ISOLATED_NOISE",
            "true_root_cause_label": "Isolated non-clustered service complaint",
            "is_cross_department": "false",
            "expected_recurrence_risk": "Low",
        })
        idx_counter += 1

    # Shuffle order chronologically while keeping linked complaint_ids clean
    combined = list(zip(records, truth_rows))
    combined.sort(key=lambda item: item[0]["created_at"])

    complaint_fields = list(records[0].keys())
    truth_fields = list(truth_rows[0].keys())

    with open(complaints_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=complaint_fields)
        writer.writeheader()
        for rec, _ in combined:
            writer.writerow(rec)

    with open(ground_truth_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=truth_fields)
        writer.writeheader()
        for _, tr in combined:
            writer.writerow(tr)

    return complaints_path, ground_truth_path


if __name__ == "__main__":
    c_path, g_path = generate_dataset()
    print(f"Generated {TOTAL_COMPLAINTS} synthetic complaints -> {c_path}")
    print(f"Generated ground truth labels -> {g_path}")
