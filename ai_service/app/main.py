import os

from fastapi import FastAPI

from hbntory.ai_service.app.agent.agent_runner import run_query_service
from hbntory.ai_service.app.agent.config import load_local_env
from hbntory.ai_service.app.agent.schemas import QueryRequest, QueryResponse
from hbntory.ai_service.app.tools.stock_tools import require_deployed_stock_database

load_local_env()
if os.getenv("HBNTORY_REQUIRE_POSTGRES") == "1":
    require_deployed_stock_database()

app = FastAPI(title="HBntory AI Query Service", version="0.1.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "ai_service"}


@app.post("/query", response_model=QueryResponse)
async def query_endpoint(payload: QueryRequest) -> QueryResponse:
    return await run_query_service(
        question=payload.question,
        include_raw_outputs=payload.include_raw_outputs,
    )