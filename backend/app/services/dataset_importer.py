"""Idempotent CSV dataset importer adapting to actual columns and handling missing values."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.ai.text_preprocessing import preprocess_text
from app.database.init_db import record_audit
from app.models.models import CitizenFeedback, Complaint, Department

logger = logging.getLogger(__name__)

KNOWN_COLUMNS = {
    "complaint_id",
    "created_at",
    "department",
    "category",
    "ward",
    "locality",
    "latitude",
    "longitude",
    "description",
    "status",
    "priority",
    "reported_channel",
    "citizen_feedback_rating",
    "resolution_days",
    "is_synthetic",
}


def _safe_float(val: Any) -> float | None:
    if val is None or pd.isna(val) or str(val).strip() == "":
        return None
    try:
        num = float(val)
        return None if pd.isna(num) else num
    except (TypeError, ValueError):
        return None


def _safe_bool(val: Any, default: bool = False) -> bool:
    if val is None or pd.isna(val):
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes", "y"}


def _parse_dt(val: Any) -> datetime:
    if val is None or pd.isna(val) or str(val).strip() == "":
        return datetime.now(timezone.utc)
    dt = pd.to_datetime(val, utc=True, errors="coerce")
    if pd.isna(dt):
        return datetime.now(timezone.utc)
    return dt.to_pydatetime()


def import_complaints_csv(db: Session, csv_path: str | Path, actor: str = "system") -> dict[str, Any]:
    """Import complaints CSV idempotently without losing extra columns or duplicating IDs."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")

    df = pd.read_csv(path)
    required_min = {"description", "department"}
    missing_req = required_min - set(df.columns)
    if missing_req:
        raise ValueError(f"CSV missing required columns: {sorted(missing_req)}")

    existing_ids = {row[0] for row in db.query(Complaint.complaint_id).all()}
    dept_map = {d.name: d for d in db.query(Department).all()}

    inserted = 0
    skipped_duplicates = 0
    missing_coords_count = 0
    synthetic_count = 0

    for idx, row in df.iterrows():
        raw_id = str(row.get("complaint_id") or "").strip()
        desc_preview = str(row.get("description") or "")
        cid = raw_id if raw_id else f"CSV-{uuid.uuid5(uuid.NAMESPACE_DNS, f'{idx}-{desc_preview}').hex[:10].upper()}"

        if cid in existing_ids:
            skipped_duplicates += 1
            continue
        existing_ids.add(cid)

        dept_name = str(row.get("department") or "General Municipal").strip()
        if dept_name not in dept_map:
            code = "".join(ch for ch in dept_name.upper() if ch.isalpha())[:6] or f"D{len(dept_map)+1}"
            new_dept = Department(code=f"{code}{len(dept_map)+1}", name=dept_name, sla_days=7)
            db.add(new_dept)
            db.flush()
            dept_map[dept_name] = new_dept

        lat = _safe_float(row.get("latitude"))
        lon = _safe_float(row.get("longitude"))
        coords_missing = lat is None or lon is None
        if coords_missing:
            missing_coords_count += 1

        is_synth = _safe_bool(row.get("is_synthetic"), default=True)
        if is_synth:
            synthetic_count += 1

        description = str(row.get("description") or "").strip()
        if not description:
            description = "No description provided in source record."

        extra = {}
        for col in df.columns:
            if col not in KNOWN_COLUMNS:
                val = row.get(col)
                extra[col] = None if pd.isna(val) else val

        rating = _safe_float(row.get("citizen_feedback_rating"))
        res_days = _safe_float(row.get("resolution_days"))
        ward = str(row.get("ward") or "Ward Unspecified").strip()

        complaint = Complaint(
            complaint_id=cid,
            created_at=_parse_dt(row.get("created_at")),
            department_id=dept_map[dept_name].id,
            department_name=dept_name,
            category=str(row.get("category") or "Uncategorized").strip(),
            ward=ward,
            locality=None if pd.isna(row.get("locality")) else str(row.get("locality")).strip(),
            latitude=lat,
            longitude=lon,
            coords_missing=coords_missing,
            description=description,
            cleaned_description=preprocess_text(description),
            status=str(row.get("status") or "Open").strip(),
            priority=str(row.get("priority") or "Medium").strip(),
            reported_channel=None if pd.isna(row.get("reported_channel")) else str(row.get("reported_channel")).strip(),
            citizen_feedback_rating=rating,
            resolution_days=res_days,
            is_synthetic=is_synth,
            data_source="synthetic_csv_import" if is_synth else "csv_import",
            extra_fields=extra or None,
        )
        db.add(complaint)
        db.flush()

        if rating is not None:
            db.add(
                CitizenFeedback(
                    complaint_id=complaint.id,
                    ward=ward,
                    rating=max(1, min(5, int(round(rating)))),
                    comment="Imported citizen satisfaction rating from dataset record.",
                    issue_resolved_confirmed=(complaint.status == "Resolved" and rating >= 4),
                    is_synthetic=is_synth,
                )
            )

        inserted += 1

    record_audit(
        db,
        actor=actor,
        actor_role="system",
        action="DATASET_IMPORTED",
        entity_type="Complaint",
        details={
            "file": str(path),
            "inserted": inserted,
            "skipped_duplicates": skipped_duplicates,
            "missing_coordinates": missing_coords_count,
            "synthetic_records": synthetic_count,
        },
    )
    db.commit()

    return {
        "file": str(path),
        "total_rows_in_csv": len(df),
        "inserted": inserted,
        "skipped_duplicates": skipped_duplicates,
        "missing_coordinates": missing_coords_count,
        "synthetic_records": synthetic_count,
        "columns_detected": list(df.columns),
    }
