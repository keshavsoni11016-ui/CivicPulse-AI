"""FastAPI entry point for CivicPulse AI (Nivaran Intelligence)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_auth import router as auth_router
from app.api.routes_core import router as core_router
from app.api.routes_operations import router as ops_router
from app.core.config import get_settings
from app.database.init_db import initialize_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db = initialize_database()
    db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "AI-Powered Grievance Root-Cause Intelligence & Repeat-Complaint Prevention Platform. "
            "Combines semantic NLP embeddings, spatial-temporal correlation, cross-department rule inference, "
            "and human-in-the-loop preventive governance."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled error during request processing: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error occurred while processing the request."},
        )

    app.include_router(auth_router)
    app.include_router(core_router)
    app.include_router(ops_router)
    return app


app = create_app()
