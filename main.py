from __future__ import annotations

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from api.routes import router as api_router
from api.websocket import router as ws_router
from config.settings import settings


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)

    app.include_router(api_router)
    app.include_router(ws_router)

    # Serve the tiny frontend
    app.mount("/frontend", StaticFiles(directory="frontend", html=False), name="frontend")

    @app.get("/")
    async def root():
        # return index.html from mounted static directory
        return {
            "ok": True,
            "app": settings.app_name,
            "hint": "Open /frontend/index.html",
        }

    return app


app = create_app()

