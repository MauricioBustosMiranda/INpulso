"""Authenticated service. The local POS demo is a separate ASGI application."""
import os
import ipaddress
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from app.api.v1.core import router
from app.api.v1.stock import router as stock_router
from app.api.v1.pos import router as pos_router
from app.api.v1.pos_sales import router as pos_sales_router

app = FastAPI(title="INpulso Core", version="1.0")


@app.middleware('http')
async def restrict_development_network(request, call_next):
    """When enabled, accept only loopback and the configured local subnet."""
    configured = os.getenv('INPULSO_DEV_NETWORK')
    if configured:
        try:
            address = ipaddress.ip_address(request.client.host)
            if not address.is_loopback and address not in ipaddress.ip_network(configured, strict=False):
                return JSONResponse({'detail': 'Acceso restringido a la red de desarrollo'}, status_code=403)
        except ValueError:
            return JSONResponse({'detail': 'Dirección de red no válida'}, status_code=403)
    return await call_next(request)
origins = os.getenv("WEB_ORIGINS", "").split(",")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in origins if o.strip()],
                   allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])
app.include_router(router)
app.include_router(stock_router)
app.include_router(pos_router)
app.include_router(pos_sales_router)
build = Path(os.environ.get('INPULSO_WEB_BUILD', str(Path(__file__).resolve().parents[2] / 'frontend' / 'dist-core')))
if build.is_dir():
    @app.get('/', include_in_schema=False)
    @app.get("/login", include_in_schema=False)
    @app.get("/registro", include_in_schema=False)
    def account_page():
        return FileResponse(build / "index.html", headers={"Cache-Control": "no-store"})

    app.mount("/", StaticFiles(directory=build, html=True), name="web")
