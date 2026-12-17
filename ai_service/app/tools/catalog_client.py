import json
from typing import Any

from mcp import ClientSession


async def call_catalog_tool(
    session: ClientSession, tool_name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    result = await session.call_tool(tool_name, arguments)
    payload = getattr(result, "structuredContent", None)
    if payload is None:
        text = "\n".join(getattr(item, "text", "") for item in result.content)
        payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Expected a catalog result object.")
    return payload


async def resolve_product_name(
    session: ClientSession, product_name: str
) -> dict[str, Any]:
    name = product_name.strip() if isinstance(product_name, str) else ""
    if not name:
        return {
            "ok": False,
            "error_code": "INVALID_PRODUCT_NAME",
            "message": "Provide a product name.",
        }

    try:
        result = await call_catalog_tool(
            session,
            "list_products",
            {"query": name, "limit": 100, "include_discontinued": True},
        )
        if not result.get("ok"):
            return result
    except Exception:
        return {
            "ok": False,
            "error_code": "PRODUCT_LOOKUP_FAILED",
            "message": "The product catalog is unavailable.",
        }

    query = name.casefold()
    matches = {
        product["product_id"]: product["name"]
        for product in result.get("products", [])
        if isinstance(product, dict)
        and isinstance(product.get("product_id"), str)
        and isinstance(product.get("name"), str)
        and query in product["name"].casefold()
    }
    exact = {
        product_id: candidate for product_id, candidate in matches.items()
        if candidate.casefold() == query
    }
    matches = exact or matches
    if len(matches) == 1:
        product_id, matched_name = next(iter(matches.items()))
        return {"ok": True, "product_id": product_id, "name": matched_name}
    if matches:
        return {
            "ok": False,
            "error_code": "AMBIGUOUS_PRODUCT_NAME",
            "message": "Multiple products match. Ask which product the user means.",
            "matches": [
                {"product_id": product_id, "name": matched_name}
                for product_id, matched_name in matches.items()
            ],
        }
    return {
        "ok": False,
        "error_code": "PRODUCT_NOT_FOUND",
        "message": "No catalog product matched that name.",
    }