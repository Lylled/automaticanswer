"""HTTP API.

The application is built by ``create_app(settings)``. Importing this module reads no
environment variables and creates nothing, so tests can build an app with their own
settings. uvicorn starts it through the factory ``app_from_env`` (see ``make run``).
"""

import logging
import os

import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from guest_rag.config import AppSettings, load_app_settings

logger = logging.getLogger(__name__)


def create_app(settings: AppSettings) -> FastAPI:
    app = FastAPI(title="guest-rag")

    @app.get("/health")
    def health() -> JSONResponse:
        """Report whether the database answers.

        A plain ``def`` (not ``async``): FastAPI runs it in a worker thread, so the blocking
        database call does not stop other requests.
        """
        try:
            with psycopg.connect(settings.database_url, connect_timeout=2) as conn:
                conn.execute("SELECT 1")
        except psycopg.Error as e:
            # Only the error class is logged: the message would include the host and port,
            # and the response must not reveal anything about the connection.
            logger.warning("Health check: database unavailable (%s)", type(e).__name__)
            return JSONResponse(
                status_code=503, content={"status": "degraded", "database": "unavailable"}
            )
        return JSONResponse(content={"status": "ok", "database": "ok"})

    return app


def app_from_env() -> FastAPI:
    """Build the app from environment variables (uvicorn ``--factory`` entry point)."""
    return create_app(load_app_settings(os.environ))
