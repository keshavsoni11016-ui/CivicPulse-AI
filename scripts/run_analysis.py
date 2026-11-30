"""Run the full AI clustering, root-cause, risk, and recommendation pipeline from CLI."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.database.init_db import initialize_database
from app.services.analysis_orchestrator import run_full_analysis


def main() -> None:
    db = initialize_database()
    try:
        summary = run_full_analysis(db=db, actor="cli_runner", actor_role="system")
        print(json.dumps(summary, indent=2, default=str))
    finally:
        db.close()


if __name__ == "__main__":
    main()
