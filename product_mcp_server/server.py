import logging
import os
from typing import Any
from mcp.server.fastmcp import FastMCP
from client import fetch_from_product_api


class _ClosedResourceLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if "ClosedResourceError" in message:
            return False
        if record.exc_info and record.exc_info[0] is not None:
            if "ClosedResourceError" in record.exc_info[0].__name__:
                return False
        return True


logging.getLogger("mcp.server.streamable_http").addFilter(_ClosedResourceLogFilter())


def _get_mcp_host() -> str:
    return os.getenv("MCP_HOST", "0.0.0.0")


def _get_mcp_port() -> int:
    raw_port = os.getenv("MCP_PORT", "8002")
    try:
        return int(raw_port)
    except ValueError:
        return 8002


def _get_mcp_transport() -> str:
    return os.getenv("MCP_TRANSPORT", "streamable-http").strip().lower()


def _extract_products_list(payload: Any) -> tuple[list[Any], dict[str, Any]]:
    if isinstance(payload, list):
        return payload, {"total_count": len(payload)}
    if isinstance(payload, dict):
        pagination = {
            key: payload[key]
            for key in ("count", "limit", "offset", "total")
            if key in payload
        }
        for key in ("results", "products", "items", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value, pagination
    return [], {}


mcp = FastMCP(
    name="product-mcp-server",
    host=_get_mcp_host(),
    port=_get_mcp_port(),
)


@mcp.tool()
async def list_products(
    limit: int = 20, offset: int = 0, query: str | None = None
) -> dict[str, Any]:
    """List products, or search the supplier catalog by name or SKU with query."""
    params: dict[str, Any] = {
        "limit": max(1, int(limit)),
        "offset": max(0, int(offset)),
    }
    if query and query.strip():
        params["q"] = query.strip()

    result = await fetch_from_product_api("/products", params=params)
    if not result.get("ok"):
        return result

    products, pagination = _extract_products_list(result.get("data"))
    return {
        "ok": True,
        "count": len(products),
        "products": products,
        **pagination,
    }


@mcp.tool()
async def get_product_details(product_id: str) -> dict[str, Any]:
    """Retrieve details for a single product by its product_id."""
    if not isinstance(product_id, str) or not product_id.strip():
        return {
            "ok": False,
            "error_code": "INVALID_PRODUCT_ID",
            "message": "product_id must be a non-empty string.",
        }

    cleaned_id = product_id.strip()
    result = await fetch_from_product_api(f"/products/{cleaned_id}")
    if not result.get("ok"):
        error_payload = dict(result)
        if error_payload.get("error_code") == "PRODUCT_NOT_FOUND":
            error_payload["product_id"] = cleaned_id
            error_payload["message"] = f"Product '{cleaned_id}' was not found in Product API."
        return error_payload

    return {
        "ok": True,
        "product_id": cleaned_id,
        "product": result.get("data"),
    }


if __name__ == "__main__":
    transport = _get_mcp_transport()
    if transport == "stdio":
        mcp.run(transport="stdio")
    elif transport == "sse":
        mcp.run(transport="sse")
    else:
        mcp.run(transport="streamable-http")