from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database.models import Base
from app.database.session import engine
from app.users.user_router import router as user_router
from app.stock.stock_router import router as stock_router
from app.branches.branch_router import router as branch_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="HBntory Backoffice", lifespan=lifespan)
app.include_router(user_router)
app.include_router(stock_router)
app.include_router(branch_router)


@app.get("/health")
def health():
    return {"status": "ok"}
