"""FastAPI application entrypoint.

Wires all routers, initialises the database, starts the MQTT client in a
background thread, and exposes a WebSocket endpoint for live updates.
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import get_settings
from backend.app.database.base import init_db, seed_demo_user
from backend.app.api.routers import (
    auth, devices, telemetry, predictions, faults, analytics, models, datasets, training, system
)
from backend.app.mqtt import start_mqtt

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pv-platform")
_settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Both steps are best-effort so a missing external DB or MQTT broker on a
    # serverless platform (e.g. Vercel) never prevents the API from booting.
    try:
        init_db()
        seed_demo_user()
        logger.info("Database initialised (demo user ensured)")
    except Exception as e:  # pragma: no cover
        logger.warning("init_db skipped: %s", e)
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

prefix = "/api/v1"
for r in (auth.router, devices.router, telemetry.router, predictions.router,
          faults.router, analytics.router, models.router, datasets.router,
          training.router, system.router):
    app.include_router(r, prefix=prefix)


# ---- WebSocket for live updates ------------------------------------------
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
    return {"name": "PV Fault Detection Platform", "version": "0.1.0",
            "docs": "/docs", "status": "/api/v1/system/health"}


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
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=_settings.app_port, reload=False)


if __name__ == "__main__":
    run()
