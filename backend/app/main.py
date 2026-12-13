"""Authenticated service. The local POS demo is a separate ASGI application."""
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.api.v1.core import router
from app.api.v1.stock import router as stock_router
from app.api.v1.pos import router as pos_router

app = FastAPI(title="INpulso Core", version="1.0")
origins = os.getenv("WEB_ORIGINS", "").split(",")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in origins if o.strip()],
                   allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])
app.include_router(router)
app.include_router(stock_router)
app.include_router(pos_router)
build = Path(__file__).resolve().parents[2] / "frontend" / "dist-core"
if build.is_dir():
    @app.get("/login", include_in_schema=False)
    @app.get("/registro", include_in_schema=False)
    def account_page():
        return FileResponse(build / "index.html")

    app.mount("/", StaticFiles(directory=build, html=True), name="web")
