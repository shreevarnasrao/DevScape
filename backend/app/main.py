"""FastAPI application entrypoint.

Responsibilities are deliberately small: configure logging, wait for the
database, create the schema, seed demo data and mount the routes.
"""

import logging
import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api.routes import router
from app.database import SessionLocal, engine
from app.domain.models import Base
from app.logging_config import configure_logging
from app.seed import seed

logger = logging.getLogger("notification.api")


def wait_for_database(retries: int = 30, delay: float = 1.0) -> None:
    """The db container may still be booting when the api starts — retry."""
    for attempt in range(1, retries + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Database is reachable (attempt %d)", attempt)
            return
        except OperationalError:
            logger.warning("Database not ready yet (attempt %d/%d)", attempt, retries)
            time.sleep(delay)
    raise RuntimeError("Could not connect to the database — giving up")


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title="Multi-Channel Notification Platform",
        description="Configurable notifications over Email / SMS / Push with "
        "pluggable providers, scheduling and per-user preferences.",
        version="1.0.0",
    )

    # The frontend is served same-origin through nginx, but CORS stays open
    # so local development (uvicorn on :8000 + static server) also works.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)

    @app.on_event("startup")
    def on_startup() -> None:
        wait_for_database()
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            seed(db)
        logger.info("Startup complete — API ready")

    return app


app = create_app()
