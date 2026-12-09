<<<<<<< HEAD
import json
import os
import re
from enum import Enum
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from app.stock_tools import (
    check_shopping_list,
    get_branch_stock,
    get_product_stock_across_branches,
)


def _load_local_env(env_path: str = ".env") -> None:
    path = Path(env_path)
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_local_env()


def _get_strata_base_url() -> str:
    return os.getenv("STRATA_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/")


def _get_strata_api_key() -> str:
    return os.getenv("STRATA_API_KEY", "").strip()


def _get_strata_model() -> str:
    return os.getenv("STRATA_MODEL", "inkling-2-mini-sq-15").strip()


def _get_mcp_server_url() -> str:
    return (
        os.getenv("MCP_SERVER_URL")
        or os.getenv("PRODUCT_MCP_URL")
        or "http://localhost:8002/mcp"
    ).strip()


def _get_max_tool_rounds() -> int:
    raw_rounds = os.getenv("MAX_TOOL_ROUNDS", "5")
    try:
        return max(1, int(raw_rounds))
    except ValueError:
        return 5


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


STOCK_OPENAI_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_product_stock_across_branches",
            "description": (
                "Read-only ORM tool returning stock quantities for a given product_id across branches."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "Product identifier to inspect across branches.",
                    }
                },
                "required": ["product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_branch_stock",
            "description": (
                "Read-only ORM tool returning all stock items and quantities for a specific branch_id."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "branch_id": {
                        "type": "integer",
                        "description": "Numeric branch ID.",
                    }
                },
                "required": ["branch_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_shopping_list",
            "description": (
                "Read-only ORM tool evaluating which branches can fulfill or partially fulfill "
                "a shopping list of items with required quantities."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "product_id": {"type": "string"},
                                "quantity": {"type": "integer", "minimum": 1},
                            },
                            "required": ["product_id", "quantity"],
                        },
                    }
                },
                "required": ["items"],
            },
        },
    },
]

LOCAL_STOCK_HANDLERS: dict[str, Any] = {
    "get_product_stock_across_branches": get_product_stock_across_branches,
    "get_branch_stock": get_branch_stock,
    "check_shopping_list": check_shopping_list,
}


def classify_question(question: str) -> QuestionType:
    text = question.strip().lower()

    shopping_patterns = [
        r"\bshopping\s*list\b",
        r"\bbuy\s+all\b",
        r"\bcart\b",
        r"\bfulfill\b",
        r"\benough\s+stock\s+for\b",
    ]
    if any(re.search(p, text) for p in shopping_patterns):
        return QuestionType.shopping_list

    stock_branch_patterns = [
        r"\bbranch(es)?\b",
        r"\bstock\b",
        r"\binventory\b",
        r"\bavailable\b",
        r"\bquantity\b",
        r"\bwhere\s+can\s+i\s+(find|get|buy)\b",
    ]
    if any(re.search(p, text) for p in stock_branch_patterns):
        return QuestionType.branch_stock

    detail_patterns = [
        r"\bdetails?\b",
        r"\bprice\b",
        r"\bdescription\b",
        r"\bspec(s|ifications)?\b",
        r"\bproduct[_\s-]*id\b",
    ]
    if any(re.search(p, text) for p in detail_patterns):
        return QuestionType.product_details

    catalog_patterns = [
        r"\bproducts?\b",
        r"\bcatalog\b",
        r"\blist\b",
        r"\bitems?\b",
    ]
    if any(re.search(p, text) for p in catalog_patterns):
        return QuestionType.product_catalog

    return QuestionType.unsupported


def _mcp_tools_to_openai_tools(mcp_tools: list[Any]) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    for tool in mcp_tools:
        formatted.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.inputSchema or {"type": "object", "properties": {}},
                },
            }
        )
    return formatted


def _parse_tool_arguments(raw_args: str | None) -> tuple[dict[str, Any], str | None]:
    if not raw_args:
        return {}, None
    try:
        parsed = json.loads(raw_args)
        if isinstance(parsed, dict):
            return parsed, None
        return {}, "Tool arguments must be a JSON object."
    except json.JSONDecodeError as exc:
        return {}, f"Invalid JSON arguments: {exc}"


def _summarize_tool_result(content_text: str) -> tuple[str, str]:
    try:
        parsed = json.loads(content_text)
        if isinstance(parsed, dict):
            if parsed.get("ok") is False:
                code = parsed.get("error_code", "TOOL_ERROR")
                msg = parsed.get("message", "Tool returned an error.")
                return "error", f"{code}: {msg}"
            if "count" in parsed:
                return "ok", f"Returned {parsed['count']} item(s)."
            if "branch_count" in parsed:
                return "ok", f"Found stock across {parsed['branch_count']} branch(es)."
            if "item_count" in parsed:
                return "ok", f"Returned {parsed['item_count']} stock item(s) for branch."
            if "fulfilling_branches" in parsed:
                return (
                    "ok",
                    f"Evaluated shopping list: {len(parsed['fulfilling_branches'])} full branch(es), "
                    f"{len(parsed.get('partial_branches', []))} partial branch(es).",
                )
            if "product_id" in parsed:
                return "ok", f"Retrieved record for product '{parsed['product_id']}'."
    except json.JSONDecodeError:
        pass
    compact = " ".join(content_text.split())
    return "ok", compact[:140] + ("..." if len(compact) > 140 else "")


def _build_system_prompt(question_type: QuestionType, tool_names: list[str]) -> str:
    tools_list = ", ".join(tool_names) if tool_names else "none"
    return (
        "You are HBntory's read-only AI Query Service assistant.\n"
        f"Classified question category: {question_type.value}.\n"
        f"Currently available tools: {tools_list}.\n"
        "Strict grounding rules:\n"
        "1. Rely ONLY on facts returned by tool calls during this request.\n"
        "2. Never invent product names, prices, descriptions, IDs, branch names, locations, or stock quantities.\n"
        "3. If a required tool returns an error or empty result, or if data is missing, "
        "state clearly that the information is unavailable from current tools.\n"
        "4. Answer concisely, accurately, and in English."
    )


async def _execute_single_tool_call(
    call: Any,
    round_num: int,
    mcp_tool_names: set[str],
    mcp_session: ClientSession | None,
    include_raw_outputs: bool,
) -> tuple[ToolCallTrace, str]:
    args, parse_error = _parse_tool_arguments(call.function.arguments)
    tool_name = call.function.name

    if parse_error:
        content_text = json.dumps(
            {
                "ok": False,
                "error_code": "INVALID_TOOL_ARGUMENTS",
                "message": parse_error,
            }
        )
        status, summary = "error", parse_error
    elif tool_name in LOCAL_STOCK_HANDLERS:
        try:
            result_obj = LOCAL_STOCK_HANDLERS[tool_name](**args)
            content_text = json.dumps(result_obj)
            status, summary = _summarize_tool_result(content_text)
        except Exception as exc:
            content_text = json.dumps(
                {
                    "ok": False,
                    "error_code": "STOCK_TOOL_EXECUTION_ERROR",
                    "message": str(exc),
                }
            )
            status, summary = "error", str(exc)
    elif tool_name in mcp_tool_names and mcp_session is not None:
        try:
            tool_result = await mcp_session.call_tool(tool_name, args)
            content_text = "\n".join(
                getattr(item, "text", str(item)) for item in tool_result.content
            )
            status, summary = _summarize_tool_result(content_text)
        except Exception as exc:
            content_text = json.dumps(
                {
                    "ok": False,
                    "error_code": "MCP_TOOL_EXECUTION_ERROR",
                    "message": str(exc),
                }
            )
            status, summary = "error", str(exc)
    else:
        content_text = json.dumps(
            {
                "ok": False,
                "error_code": "TOOL_NOT_AVAILABLE",
                "message": f"Tool '{tool_name}' is not available.",
            }
        )
        status, summary = "error", f"Tool '{tool_name}' unavailable."

    trace = ToolCallTrace(
        round=round_num,
        tool_call_id=call.id,
        tool_name=tool_name,
        arguments=args,
        status=status,
        summary=summary,
        raw_output=content_text if include_raw_outputs else None,
    )
    return trace, content_text


async def _run_agent_loop(
    question: str,
    question_type: QuestionType,
    mcp_tool_names: list[str],
    combined_openai_tools: list[dict[str, Any]],
    mcp_session: ClientSession | None,
    include_raw_outputs: bool,
) -> QueryResponse:
    api_key = _get_strata_api_key()
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="STRATA_API_KEY is not configured.",
        )

    client = AsyncOpenAI(
        base_url=_get_strata_base_url(),
        api_key=api_key,
    )
    model = _get_strata_model()
    max_rounds = _get_max_tool_rounds()
    traces: list[ToolCallTrace] = []

    local_tool_names = list(LOCAL_STOCK_HANDLERS.keys())
    all_tool_names = mcp_tool_names + [t for t in local_tool_names if t not in mcp_tool_names]
    mcp_tool_set = set(mcp_tool_names)

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": _build_system_prompt(question_type, all_tool_names),
        },
        {"role": "user", "content": question},
    ]

    for round_num in range(1, max_rounds + 1):
        response = await client.chat.completions.create(
            model=model,
            messages=messages,
            tools=combined_openai_tools or None,
        )
        assistant_msg = response.choices[0].message
        tool_calls = assistant_msg.tool_calls or []

        if not tool_calls:
            return QueryResponse(
                supported=True,
                question_type=question_type,
                answer=assistant_msg.content or "No response generated.",
                available_tools=all_tool_names,
                tool_calls=traces,
            )

        messages.append(assistant_msg.model_dump(exclude_none=True))

        for call in tool_calls:
            trace, content_text = await _execute_single_tool_call(
                call=call,
                round_num=round_num,
                mcp_tool_names=mcp_tool_set,
                mcp_session=mcp_session,
                include_raw_outputs=include_raw_outputs,
            )
            traces.append(trace)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": content_text,
                }
            )

    return QueryResponse(
        supported=True,
        question_type=question_type,
        answer="Maximum tool-calling rounds reached before producing a final response.",
        available_tools=all_tool_names,
        tool_calls=traces,
    )


async def run_query_service(question: str, include_raw_outputs: bool = False) -> QueryResponse:
    question_type = classify_question(question)

    if question_type == QuestionType.unsupported:
        return QueryResponse(
            supported=False,
            question_type=question_type,
            answer=(
                "This question type is not supported by the AI Query Service. "
                "Supported queries cover product catalog/details, branch stock availability, and shopping list checks."
            ),
            available_tools=[],
            tool_calls=[],
        )

    mcp_url = _get_mcp_server_url()
    combined_tools = list(STOCK_OPENAI_TOOLS)

    try:
        async with streamablehttp_client(mcp_url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools_response = await session.list_tools()
                mcp_tool_names = [tool.name for tool in tools_response.tools]
                combined_tools.extend(_mcp_tools_to_openai_tools(tools_response.tools))

                return await _run_agent_loop(
                    question=question,
                    question_type=question_type,
                    mcp_tool_names=mcp_tool_names,
                    combined_openai_tools=combined_tools,
                    mcp_session=session,
                    include_raw_outputs=include_raw_outputs,
                )
    except HTTPException:
        raise
    except Exception:
        return await _run_agent_loop(
            question=question,
            question_type=question_type,
            mcp_tool_names=[],
            combined_openai_tools=STOCK_OPENAI_TOOLS,
            mcp_session=None,
            include_raw_outputs=include_raw_outputs,
        )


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
=======
import json
import os
import re
from enum import Enum
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from openai import AsyncOpenAI
from pydantic import BaseModel, Field


def _load_local_env(env_path: str = ".env") -> None:
    path = Path(env_path)
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_local_env()


def _get_strata_base_url() -> str:
    return os.getenv("STRATA_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/")


def _get_strata_api_key() -> str:
    return os.getenv("STRATA_API_KEY", "").strip()


def _get_strata_model() -> str:
    return os.getenv("STRATA_MODEL", "inkling-2-mini-sq-15").strip()


def _get_mcp_server_url() -> str:
    return os.getenv("MCP_SERVER_URL", "http://localhost:8002/mcp").strip()


def _get_max_tool_rounds() -> int:
    raw_rounds = os.getenv("MAX_TOOL_ROUNDS", "5")
    try:
        return max(1, int(raw_rounds))
    except ValueError:
        return 5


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
    available_mcp_tools: list[str]
    tool_calls: list[ToolCallTrace]


def classify_question(question: str) -> QuestionType:
    text = question.strip().lower()

    shopping_patterns = [
        r"\bshopping\s*list\b",
        r"\bbuy\s+all\b",
        r"\bcart\b",
        r"قائمة\s*(مشتريات|تسوق|منتجات)",
        r"أغراض",
        r"تكفي\s*(لـ|لكل)",
    ]
    if any(re.search(p, text) for p in shopping_patterns):
        return QuestionType.shopping_list

    stock_branch_patterns = [
        r"\bbranch(es)?\b",
        r"\bstock\b",
        r"\binventory\b",
        r"\bavailable\b",
        r"\bquantity\b",
        r"\bwhere\s+can\s+i\s+(find|get|buy)\b",
        r"فرع",
        r"فروع",
        r"مخزون",
        r"كمية",
        r"متوفر",
        r"متوفرة",
        r"أين\s*(أجد|أحصل|يتوفر)",
    ]
    if any(re.search(p, text) for p in stock_branch_patterns):
        return QuestionType.branch_stock

    detail_patterns = [
        r"\bdetails?\b",
        r"\bprice\b",
        r"\bdescription\b",
        r"\bspec(s|ifications)?\b",
        r"\bproduct[_\s-]*id\b",
        r"تفاصيل",
        r"سعر",
        r"وصف",
        r"مواصفات",
    ]
    if any(re.search(p, text) for p in detail_patterns):
        return QuestionType.product_details

    catalog_patterns = [
        r"\bproducts?\b",
        r"\bcatalog\b",
        r"\blist\b",
        r"\bitems?\b",
        r"منتج",
        r"منتجات",
        r"كتالوج",
        r"قائمة\s*المنتجات",
    ]
    if any(re.search(p, text) for p in catalog_patterns):
        return QuestionType.product_catalog

    return QuestionType.unsupported


def _mcp_tools_to_openai_tools(mcp_tools: list[Any]) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    for tool in mcp_tools:
        formatted.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.inputSchema or {"type": "object", "properties": {}},
                },
            }
        )
    return formatted


def _parse_tool_arguments(raw_args: str | None) -> tuple[dict[str, Any], str | None]:
    if not raw_args:
        return {}, None
    try:
        parsed = json.loads(raw_args)
        if isinstance(parsed, dict):
            return parsed, None
        return {}, "Tool arguments must be a JSON object."
    except json.JSONDecodeError as exc:
        return {}, f"Invalid JSON arguments: {exc}"


def _summarize_tool_result(content_text: str) -> tuple[str, str]:
    try:
        parsed = json.loads(content_text)
        if isinstance(parsed, dict):
            if parsed.get("ok") is False:
                code = parsed.get("error_code", "TOOL_ERROR")
                msg = parsed.get("message", "Tool returned an error.")
                return "error", f"{code}: {msg}"
            if "count" in parsed:
                return "ok", f"Returned {parsed['count']} item(s)."
            if "product_id" in parsed:
                return "ok", f"Retrieved product '{parsed['product_id']}'."
    except json.JSONDecodeError:
        pass
    compact = " ".join(content_text.split())
    return "ok", compact[:140] + ("..." if len(compact) > 140 else "")


def _build_system_prompt(question_type: QuestionType, tool_names: list[str]) -> str:
    tools_list = ", ".join(tool_names) if tool_names else "none"
    return (
        "You are HBntory's read-only AI Query Service assistant.\n"
        f"Classified question category: {question_type.value}.\n"
        f"Currently available MCP tools: {tools_list}.\n"
        "Strict grounding rules:\n"
        "1. Rely ONLY on facts returned by MCP tool calls during this request.\n"
        "2. Never invent product names, prices, descriptions, IDs, branch names, locations, or stock quantities.\n"
        "3. If a required tool is missing from available MCP tools or returns an error/empty result, "
        "state clearly that the information is unavailable from current tools.\n"
        "4. Answer concisely and clearly in the same language as the user's question."
    )


async def run_query_service(question: str, include_raw_outputs: bool = False) -> QueryResponse:
    question_type = classify_question(question)

    if question_type == QuestionType.unsupported:
        return QueryResponse(
            supported=False,
            question_type=question_type,
            answer=(
                "هذا النوع من الأسئلة غير مدعوم في خدمة استعلام العملاء. "
                "يمكنني المساعدة فقط في استعلامات المنتجات، وتوفر المخزون والفروع عند توفر أدواتها."
            ),
            available_mcp_tools=[],
            tool_calls=[],
        )

    api_key = _get_strata_api_key()
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="STRATA_API_KEY is not configured.",
        )

    client = AsyncOpenAI(
        base_url=_get_strata_base_url(),
        api_key=api_key,
    )
    model = _get_strata_model()
    mcp_url = _get_mcp_server_url()
    max_rounds = _get_max_tool_rounds()
    traces: list[ToolCallTrace] = []

    try:
        async with streamablehttp_client(mcp_url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools_response = await session.list_tools()
                tool_names = [tool.name for tool in tools_response.tools]
                openai_tools = _mcp_tools_to_openai_tools(tools_response.tools)

                messages: list[dict[str, Any]] = [
                    {
                        "role": "system",
                        "content": _build_system_prompt(question_type, tool_names),
                    },
                    {"role": "user", "content": question},
                ]

                for round_num in range(1, max_rounds + 1):
                    response = await client.chat.completions.create(
                        model=model,
                        messages=messages,
                        tools=openai_tools or None,
                    )
                    assistant_msg = response.choices[0].message
                    tool_calls = assistant_msg.tool_calls or []

                    if not tool_calls:
                        return QueryResponse(
                            supported=True,
                            question_type=question_type,
                            answer=assistant_msg.content or "No response generated.",
                            available_mcp_tools=tool_names,
                            tool_calls=traces,
                        )

                    messages.append(assistant_msg.model_dump(exclude_none=True))

                    for call in tool_calls:
                        args, parse_error = _parse_tool_arguments(call.function.arguments)
                        if parse_error:
                            content_text = json.dumps(
                                {
                                    "ok": False,
                                    "error_code": "INVALID_TOOL_ARGUMENTS",
                                    "message": parse_error,
                                }
                            )
                            status, summary = "error", parse_error
                        elif call.function.name not in tool_names:
                            content_text = json.dumps(
                                {
                                    "ok": False,
                                    "error_code": "TOOL_NOT_AVAILABLE",
                                    "message": f"Tool '{call.function.name}' is not available on MCP server.",
                                }
                            )
                            status, summary = "error", f"Tool '{call.function.name}' unavailable."
                        else:
                            try:
                                tool_result = await session.call_tool(call.function.name, args)
                                content_text = "\n".join(
                                    getattr(item, "text", str(item)) for item in tool_result.content
                                )
                                status, summary = _summarize_tool_result(content_text)
                            except Exception as exc:
                                content_text = json.dumps(
                                    {
                                        "ok": False,
                                        "error_code": "MCP_TOOL_EXECUTION_ERROR",
                                        "message": str(exc),
                                    }
                                )
                                status, summary = "error", str(exc)

                        traces.append(
                            ToolCallTrace(
                                round=round_num,
                                tool_call_id=call.id,
                                tool_name=call.function.name,
                                arguments=args,
                                status=status,
                                summary=summary,
                                raw_output=content_text if include_raw_outputs else None,
                            )
                        )

<<<<<<< HEAD
            return "Reached maximum tool-calling rounds without a final response."
>>>>>>> 98a2187 (feat(ai-query-service): implement environment variable loading and enhance MCP tool integration)
=======
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call.id,
                                "content": content_text,
                            }
                        )

                return QueryResponse(
                    supported=True,
                    question_type=question_type,
                    answer="تم الوصول إلى الحد الأقصى لجولات استدعاء الأدوات قبل إنتاج إجابة نهائية.",
                    available_mcp_tools=tool_names,
                    tool_calls=traces,
                )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to communicate with MCP server or model provider: {exc}",
        ) from exc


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
>>>>>>> ea9c514 (feat(ai-query-service): enhance query handling with new question types and structured responses)
