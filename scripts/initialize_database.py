"""Initialize CivicPulse AI database schema and seed baseline departments & demo users."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.database.init_db import initialize_database
from app.database.session import db_state


def main() -> None:
    db = initialize_database()
    try:
        print(f"Database initialized successfully using backend='{db_state.backend_type}' (fallback={db_state.fallback_used})")
        if db_state.fallback_reason:
            print(f"Note: {db_state.fallback_reason}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
