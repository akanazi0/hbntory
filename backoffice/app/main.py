from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.auth.auth_dependencies import get_current_user
from app.auth.auth_router import router as auth_router
from app.branches.branch_router import router as branch_router
from app.database.models import Base
from app.database.session import engine
from app.stock.stock_router import router as stock_router
from app.users.user_router import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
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


@app.get("/", include_in_schema=False)
def root_redirect():
    return RedirectResponse(url="/backoffice/web/login/")


app.mount("/backoffice/web", StaticFiles(directory="web", html=True), name="web")
