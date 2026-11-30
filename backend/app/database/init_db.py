"""Database initialization, schema creation, and demo user/department seeding."""

from __future__ import annotations

import logging
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.session import Base, db_state, init_engine
from app.models.models import AuditLog, Department, User

logger = logging.getLogger(__name__)

DEFAULT_DEPARTMENTS = [
    ("ROADS", "Roads & Highways", "Er. Rajesh Kulkarni", 7, "Pavement maintenance, potholes, footpaths, and road sub-base repairs."),
    ("WATER", "Water Supply", "Er. Meera Deshmukh", 5, "Potable distribution mains, pressure valves, and pipeline leakage control."),
    ("DRAIN", "Stormwater & Drainage", "Er. Sandeep Joshi", 5, "Stormwater grates, culverts, sewer lines, and waterlogging mitigation."),
    ("POWER", "Street Lighting & Power", "Er. Kavita Nair", 3, "Feeder pillars, public LED streetlights, and LT cable safety."),
    ("WASTE", "Solid Waste & Sanitation", "Dr. Amitabh Gokhale", 2, "Waste collection, transfer bins, drain-side dumping, and sanitation."),
    ("TRAFF", "Traffic & Signals", "Insp. Vikram Shinde", 4, "Signal controllers, junction geometry, signage, and congestion relief."),
]


def initialize_database(database_url_override: str | None = None) -> Session:
    """Create all tables and seed baseline departments and demo RBAC accounts idempotently."""
    engine = init_engine(database_url_override)
    Base.metadata.create_all(bind=engine)

    settings = get_settings()
    db = db_state.SessionLocal()
    try:
        for code, name, head, sla, desc in DEFAULT_DEPARTMENTS:
            existing_dept = db.query(Department).filter(Department.name == name).first()
            if not existing_dept:
                db.add(Department(code=code, name=name, head_officer=head, sla_days=sla, description=desc))

        if not db.query(User).filter(User.username == settings.DEMO_ADMIN_USERNAME).first():
            db.add(
                User(
                    username=settings.DEMO_ADMIN_USERNAME,
                    full_name="Municipal Commissioner (Demo Admin)",
                    role="admin",
                    department_name="Command Center",
                    password_hash=hash_password(settings.DEMO_ADMIN_PASSWORD),
                    is_active=True,
                )
            )

        if not db.query(User).filter(User.username == settings.DEMO_OFFICER_USERNAME).first():
            db.add(
                User(
                    username=settings.DEMO_OFFICER_USERNAME,
                    full_name="Joint Infrastructure Officer (Demo)",
                    role="officer",
                    department_name="Roads & Highways",
                    password_hash=hash_password(settings.DEMO_OFFICER_PASSWORD),
                    is_active=True,
                )
            )

        db.commit()
    except Exception:
        db.rollback()
        raise
    return db


def record_audit(
    db: Session,
    actor: str,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            actor=actor,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details or {},
        )
    )
