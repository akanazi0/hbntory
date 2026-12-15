import json
from typing import Any

from fastapi import HTTPException
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from openai import AsyncOpenAI

from hbntory.ai_service.app.tools.catalog_tools import add_stock_product_names, resolve_product_name
from hbntory.ai_service.app.agent.classifier_prompt import build_system_prompt, classify_question, uses_arabic
from hbntory.ai_service.app.agent.config import (
    get_max_tool_rounds,
    get_mcp_server_url,
    get_strata_api_key,
    get_strata_base_url,
    get_strata_model,
)
from hbntory.ai_service.app.agent.schemas import QueryResponse, QuestionType, ToolCallTrace
from hbntory.ai_service.app.agent.tool_registry import (
    LOCAL_STOCK_HANDLERS,
    STOCK_OPENAI_TOOLS,
    mcp_tools_to_openai_tools,
    parse_tool_arguments,
    summarize_tool_result,
)


async def _execute_stock_tool(
    tool_name: str,
    args: dict[str, Any],
    mcp_tool_names: set[str],
    mcp_session: ClientSession | None,
) -> dict[str, Any]:
    catalog_product = None
    if tool_name == "get_product_stock_across_branches" and "product_name" in args:
        if mcp_session is None or "list_products" not in mcp_tool_names:
            return {
                "ok": False,
                "error_code": "PRODUCT_LOOKUP_FAILED",
                "message": "The product catalog is unavailable for name lookup.",
            }
        catalog_product = await resolve_product_name(mcp_session, args["product_name"])
        if not catalog_product.get("ok"):
            return catalog_product
        args = {"product_id": catalog_product["product_id"]}

    result = LOCAL_STOCK_HANDLERS[tool_name](**args)
    if (
        result.get("ok")
        and catalog_product
        and result["product_id"].casefold() == catalog_product["product_id"].casefold()
    ):
        result["name"] = catalog_product["name"]
    if mcp_session is not None and "get_product_names" in mcp_tool_names:
        await add_stock_product_names(mcp_session, result)
    return result


async def _execute_single_tool_call(
    call: Any,
    round_num: int,
    mcp_tool_names: set[str],
    mcp_session: ClientSession | None,
    include_raw_outputs: bool,
) -> tuple[ToolCallTrace, str]:
    args, parse_error = parse_tool_arguments(call.function.arguments)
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
            result_obj = await _execute_stock_tool(tool_name, args, mcp_tool_names, mcp_session)
            content_text = json.dumps(result_obj)
            status, summary = summarize_tool_result(content_text)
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
            status, summary = summarize_tool_result(content_text)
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
    api_key = get_strata_api_key()
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="STRATA_API_KEY is not configured.",
        )

    client = AsyncOpenAI(
        base_url=get_strata_base_url(),
        api_key=api_key,
    )
    model = get_strata_model()
    max_rounds = get_max_tool_rounds()
    traces: list[ToolCallTrace] = []

    local_tool_names = list(LOCAL_STOCK_HANDLERS.keys())
    all_tool_names = mcp_tool_names + [t for t in local_tool_names if t not in mcp_tool_names]
    mcp_tool_set = set(mcp_tool_names)
    arabic = uses_arabic(question)
    answer_language = "Arabic" if arabic else "English"

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": build_system_prompt(question_type, all_tool_names, answer_language),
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
                answer=assistant_msg.content or (
                    "لم يتم إنشاء رد." if arabic else "No response generated."
                ),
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
        answer=(
            "تم الوصول إلى الحد الأقصى لمحاولات البحث قبل الحصول على إجابة."
            if arabic else "Maximum tool-calling rounds reached before producing a final response."
        ),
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
                "هذا السؤال خارج نطاق مساعد المخزون. يمكنك السؤال عن المنتجات أو الفروع أو المخزون أو قائمة التسوق."
                if uses_arabic(question)
                else "This question type is not supported by the AI Query Service. "
                "Supported queries cover product catalog/details, branch stock availability, and shopping list checks."
            ),
            available_tools=[],
            tool_calls=[],
        )

    mcp_url = get_mcp_server_url()
    combined_tools = list(STOCK_OPENAI_TOOLS)

    try:
        async with streamablehttp_client(mcp_url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools_response = await session.list_tools()
                mcp_tool_names = [tool.name for tool in tools_response.tools]
                combined_tools.extend(mcp_tools_to_openai_tools(tools_response.tools))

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