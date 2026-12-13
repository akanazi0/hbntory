import os
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.auth.auth_dependencies import get_current_user
from app.auth.auth_router import router as auth_router
from app.branches.branch_router import router as branch_router
from app.database.schema import initialize_database
from app.database.session import engine
from app.stock.stock_router import router as stock_router
from app.users.user_router import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database(engine)
    yield


app = FastAPI(title="HBntory Backoffice", lifespan=lifespan)

protected = [Depends(get_current_user)]

app.include_router(auth_router)
app.include_router(user_router, dependencies=protected)
app.include_router(stock_router, dependencies=protected)
app.include_router(branch_router, dependencies=protected)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/catalog/products", dependencies=protected)
async def catalog_products(limit: int = Query(default=100, ge=1, le=100)):
    base_url = os.getenv("PRODUCT_API_URL", "http://localhost:5001").rstrip("/")
    prefix = os.getenv("PRODUCT_API_PREFIX", "/api/v1").strip("/")
    catalog_url = f"{base_url}/{prefix}/products" if prefix else f"{base_url}/products"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(catalog_url, params={"limit": limit})
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Product catalog unavailable") from exc


@app.get("/", include_in_schema=False)
def root_redirect():
    return RedirectResponse(url="/backoffice/web/login/")


app.mount("/backoffice/web", StaticFiles(directory="web", html=True), name="web")
