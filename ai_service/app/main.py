import json
import os
from pathlib import Path
from typing import Any
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from openai import AsyncOpenAI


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


async def ask_agent_with_mcp(question: str) -> str:
    api_key = _get_strata_api_key()
    if not api_key:
        return "STRATA_API_KEY is not configured. Set it in your local .env or environment."

    client = AsyncOpenAI(
        base_url=_get_strata_base_url(),
        api_key=api_key,
    )
    model = _get_strata_model()
    mcp_url = _get_mcp_server_url()
    max_rounds = _get_max_tool_rounds()

    async with streamablehttp_client(mcp_url) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools_response = await session.list_tools()
            openai_tools = _mcp_tools_to_openai_tools(tools_response.tools)

            messages: list[dict[str, Any]] = [
                {
                    "role": "system",
                    "content": (
                        "You are an inventory assistant. Use the provided product MCP tools "
                        "to list products or retrieve product details. Never invent product details; "
                        "if a tool returns an error or missing data, state clearly that it is unavailable."
                    ),
                },
                {"role": "user", "content": question},
            ]

            for _ in range(max_rounds):
                response = await client.chat.completions.create(
                    model=model,
                    messages=messages,
                    tools=openai_tools,
                )
                assistant_msg = response.choices[0].message
                tool_calls = assistant_msg.tool_calls or []

                if not tool_calls:
                    return assistant_msg.content or "No response generated."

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
                    else:
                        try:
                            tool_result = await session.call_tool(call.function.name, args)
                            content_text = "\n".join(
                                getattr(item, "text", str(item)) for item in tool_result.content
                            )
                        except Exception as exc:
                            content_text = json.dumps(
                                {
                                    "ok": False,
                                    "error_code": "MCP_TOOL_EXECUTION_ERROR",
                                    "message": str(exc),
                                }
                            )

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": content_text,
                        }
                    )

            return "Reached maximum tool-calling rounds without a final response."