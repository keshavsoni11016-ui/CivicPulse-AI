"""Idempotently import output/complaints.csv into the CivicPulse AI database."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.database.init_db import initialize_database
from app.services.dataset_importer import import_complaints_csv


def main() -> None:
    settings = get_settings()
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT_DIR / "output" / "complaints.csv"
    db = initialize_database()
    try:
        result = import_complaints_csv(db=db, csv_path=csv_path, actor="cli_importer")
        print("Import completed:", result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
