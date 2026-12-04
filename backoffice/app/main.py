from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database.schema import Base
from app.database.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="HBntory Backoffice", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}
