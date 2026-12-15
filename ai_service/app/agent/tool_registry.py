import json
from typing import Any

from hbntory.ai_service.app.tools.stock_tools import (
    check_shopping_list,
    get_branch_stock,
    get_product_stock_across_branches,
    list_branches,
)

STOCK_OPENAI_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_branches",
            "description": "Look up the recorded branch names, locations, and IDs.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_stock_across_branches",
            "description": (
                "Return live SQL stock quantities for one product across branches. "
                "Supply its product_id if the user gives a code, or product_name to resolve a catalog name first."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "The product ID or SKU, such as HB-MSE-4201.",
                    },
                    "product_name": {
                        "type": "string",
                        "description": "The product name as given by the user. Use this in place of product_id.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_branch_stock",
            "description": (
                "Read-only ORM tool returning stock items and quantities for one branch. "
                "Supply its name or city, or a known numeric ID."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "branch_id": {
                        "type": "integer",
                        "description": "Use only when the numeric branch ID is known.",
                    },
                    "branch_name": {
                        "type": "string",
                        "description": "Branch name or city from the question, such as Riyadh Branch.",
                    },
                },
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
    "list_branches": list_branches,
    "check_shopping_list": check_shopping_list,
}


def mcp_tools_to_openai_tools(mcp_tools: list[Any]) -> list[dict[str, Any]]:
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


def parse_tool_arguments(raw_args: str | None) -> tuple[dict[str, Any], str | None]:
    if not raw_args:
        return {}, None
    try:
        parsed = json.loads(raw_args)
        if isinstance(parsed, dict):
            return parsed, None
        return {}, "Tool arguments must be a JSON object."
    except json.JSONDecodeError as exc:
        return {}, f"Invalid JSON arguments: {exc}"


def summarize_tool_result(content_text: str) -> tuple[str, str]:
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