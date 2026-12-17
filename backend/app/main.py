"""FastAPI application entrypoint.

Wires all routers, initialises the database, starts the MQTT client in a
background thread (when not on serverless), exposes WebSockets, and logs
unexpected exceptions cleanly without leaking internal secrets.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pv-platform")

_BOOT_ERROR: str | None = None

try:
    from backend.app.api.routers import (
        analytics,
        auth,
        datasets,
        devices,
        faults,
        models,
        predictions,
        system,
        telemetry,
        training,
    )
    from backend.app.core.config import get_settings
    from backend.app.database.base import init_db, seed_demo_user
    from backend.app.mqtt import start_mqtt

    _settings = get_settings()
except Exception as exc:  # pragma: no cover
    _BOOT_ERROR = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
    logger.exception("Critical startup import error: %s", exc)
    _settings = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    if _BOOT_ERROR is None:
        try:
            init_db()
            seed_demo_user()
            logger.info("Database initialised (demo user ensured)")
        except Exception as e:  # pragma: no cover
            logger.exception("init_db skipped: %s", e)
        try:
            start_mqtt()
        except Exception as e:  # pragma: no cover
            logger.warning("MQTT start skipped: %s", e)
    yield


app = FastAPI(
    title="Photovoltaic Fault Detection Platform",
    description="ML-based solar PV fault detection and classification using electrical signal analysis.",
    version="0.2.0",
    lifespan=lifespan,
)

cors_origins = [
    o.strip()
    for o in os.environ.get(
        "CORS_ALLOW_ORIGINS",
        "https://ml-model-electronics-ocd2.vercel.app,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins if "*" not in cors_origins else ["*"],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Check server logs for details."},
    )


if _BOOT_ERROR is not None:
    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
    def degraded_api(path: str):
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "detail": "Backend startup import error", "error": _BOOT_ERROR},
        )
else:
    prefix = "/api/v1"
    for r in (
        auth.router,
        devices.router,
        telemetry.router,
        predictions.router,
        faults.router,
        analytics.router,
        models.router,
        datasets.router,
        training.router,
        system.router,
    ):
        app.include_router(r, prefix=prefix)


class _ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = _ConnectionManager()


@app.get("/", tags=["root"])
def root():
    return {
        "name": "PV Fault Detection Platform",
        "version": "0.2.0",
        "docs": "/docs",
        "status": "/api/v1/system/health",
    }


@app.websocket("/ws/live")
async def ws_live(ws: WebSocket):
    await manager.connect(ws)
    try:
        while True:
            await ws.send_text(json.dumps({"type": "heartbeat"}))
            await asyncio.sleep(10)
    except WebSocketDisconnect:
        manager.disconnect(ws)


def run() -> None:
    import uvicorn

    port = _settings.app_port if _settings else 8000
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=port, reload=False)


if __name__ == "__main__":
    run()
