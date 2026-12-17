"""Vercel serverless entrypoint wrapping the FastAPI application."""

from __future__ import annotations

import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    from backend.app.main import app  # noqa: E402
except Exception as exc:  # pragma: no cover - diagnostic fallback if cold-start import fails
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse

    _err = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
    app = FastAPI(title="PV Fault Detection Platform (Degraded Boot)")

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
    def degraded_boot(path: str):
        return JSONResponse(
            status_code=503,
            content={
                "status": "degraded",
                "detail": "Backend failed to import dependencies on serverless runtime.",
                "error": _err,
            },
        )
