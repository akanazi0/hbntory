from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class QuestionType(str, Enum):
    product_catalog = "product_catalog"
    product_details = "product_details"
    branch_stock = "branch_stock"
    shopping_list = "shopping_list"
    unsupported = "unsupported"


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    include_raw_outputs: bool = False


class ToolCallTrace(BaseModel):
    round: int
    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any]
    status: str
    summary: str
    raw_output: str | None = None


class QueryResponse(BaseModel):
    supported: bool
    question_type: QuestionType
    answer: str
    available_tools: list[str]
    tool_calls: list[ToolCallTrace]