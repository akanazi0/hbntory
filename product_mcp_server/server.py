import asyncio
import logging
import os
from typing import Any
from urllib.parse import quote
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
    host = os.getenv("MCP_HOST", "").strip()
    if not host:
        raise ValueError("MCP_HOST is not configured.")
    return host


def _get_mcp_port() -> int:
    raw_port = os.getenv("MCP_PORT", "").strip()
    if not raw_port:
        raise ValueError("MCP_PORT is not configured.")
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError("MCP_PORT must be a valid integer.") from exc
    if not (1 <= port <= 65535):
        raise ValueError("MCP_PORT must be between 1 and 65535.")
    return port


def _get_mcp_transport() -> str:
    transport = os.getenv("MCP_TRANSPORT", "").strip().lower()
    if transport not in {"stdio", "sse", "streamable-http"}:
        raise ValueError(
            "MCP_TRANSPORT must be one of: stdio, sse, streamable-http."
        )
    return transport


def _extract_products_list(payload: Any) -> tuple[list[Any], dict[str, Any]]:
    if isinstance(payload, list):
        return payload, {"total_count": len(payload)}
    if isinstance(payload, dict):
        pagination = {
            key: value
            for key in ("count", "limit", "offset", "total")
            if type(value := payload.get(key)) is int
        }
        for key in ("results", "products", "items", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value, pagination
    return [], {}


CATALOG_FIELDS = (
    "id", "sku", "description", "category", "brand", "supplier_id",
    "supplier_name", "unit_price", "currency", "discontinued", "weight_kg",
    "updated_at",
)


def _catalog_product(payload: Any) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return None

    product_id = payload.get("product_id")
    if not isinstance(product_id, str) or not product_id.strip():
        product_id = payload.get("sku")
    if not isinstance(product_id, str) or not product_id.strip():
        return None

    product: dict[str, Any] = {"product_id": product_id.strip()}
    name = payload.get("name")
    if isinstance(name, str) and name.strip():
        product["name"] = name.strip()
    for field in CATALOG_FIELDS:
        value = payload.get(field)
        if isinstance(value, (str, int, float, bool)):
            product[field] = value
    tags = payload.get("tags")
    if isinstance(tags, list):
        product["tags"] = [tag for tag in tags if isinstance(tag, str)]
    return product


mcp = FastMCP(
    name="product-mcp-server",
    host=_get_mcp_host(),
    port=_get_mcp_port(),
)


@mcp.tool()
async def list_products(
    limit: int = 20,
    offset: int = 0,
    query: str | None = None,
    include_discontinued: bool = False,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "limit": max(1, int(limit)),
        "offset": max(0, int(offset)),
    }
    if query and query.strip():
        params["q"] = query.strip()
    if include_discontinued:
        params["include_discontinued"] = True

    result = await fetch_from_product_api("/products", params=params)
    if not result.get("ok"):
        return result

    products, pagination = _extract_products_list(result.get("data"))
    catalog = [product for item in products if (product := _catalog_product(item)) is not None]
    return {
        "ok": True,
        "count": len(catalog),
        "products": catalog,
        **pagination,
    }


@mcp.tool()
async def get_product_details(product_id: str) -> dict[str, Any]:
    if not isinstance(product_id, str) or not product_id.strip():
        return {
            "ok": False,
            "error_code": "INVALID_PRODUCT_ID",
            "message": "product_id must be a non-empty string.",
        }

    cleaned_id = product_id.strip()
    result = await fetch_from_product_api(f"/products/{quote(cleaned_id, safe='')}")
    if not result.get("ok"):
        error_payload = dict(result)
        if error_payload.get("error_code") == "PRODUCT_NOT_FOUND":
            error_payload["product_id"] = cleaned_id
            error_payload["message"] = f"Product '{cleaned_id}' was not found in Product API."
        return error_payload

    product = _catalog_product(result.get("data"))
    if product is None:
        return {
            "ok": False,
            "error_code": "INVALID_PRODUCT_API_RESPONSE",
            "message": "Product API did not return a product ID or SKU.",
        }
    return {
        "ok": True,
        "product_id": cleaned_id,
        "product": product,
    }


@mcp.tool()
async def get_product_names(product_ids: list[str]) -> dict[str, Any]:
    pending = {product_id.strip() for product_id in product_ids if product_id.strip()}
    names: dict[str, str] = {}

    if len(pending) > 1:
        catalog = await list_products(limit=100, include_discontinued=True)
        if not catalog.get("ok"):
            return catalog
        for product in catalog["products"]:
            if product["product_id"] in pending and "name" in product:import asyncio
import logging
import os
from typing import Any
from urllib.parse import quote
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
    host = os.getenv("MCP_HOST", "").strip()
    if not host:
        raise ValueError("MCP_HOST is not configured.")
    return host


def _get_mcp_port() -> int:
    raw_port = os.getenv("MCP_PORT", "").strip()
    if not raw_port:
        raise ValueError("MCP_PORT is not configured.")
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError("MCP_PORT must be a valid integer.") from exc
    if not (1 <= port <= 65535):
        raise ValueError("MCP_PORT must be between 1 and 65535.")
    return port


def _get_mcp_transport() -> str:
    transport = os.getenv("MCP_TRANSPORT", "").strip().lower()
    if transport not in {"stdio", "sse", "streamable-http"}:
        raise ValueError(
            "MCP_TRANSPORT must be one of: stdio, sse, streamable-http."
        )
    return transport


def _extract_products_list(payload: Any) -> tuple[list[Any], dict[str, Any]]:
    if isinstance(payload, list):
        return payload, {"total_count": len(payload)}
    if isinstance(payload, dict):
        pagination = {
            key: value
            for key in ("count", "limit", "offset", "total")
            if type(value := payload.get(key)) is int
        }
        for key in ("results", "products", "items", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value, pagination
    return [], {}


CATALOG_FIELDS = (
    "id", "sku", "description", "category", "brand", "supplier_id",
    "supplier_name", "unit_price", "currency", "discontinued", "weight_kg",
    "updated_at",
)


def _catalog_product(payload: Any) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return None

    product_id = payload.get("product_id")
    if not isinstance(product_id, str) or not product_id.strip():
        product_id = payload.get("sku")
    if not isinstance(product_id, str) or not product_id.strip():
        return None

    product: dict[str, Any] = {"product_id": product_id.strip()}
    name = payload.get("name")
    if isinstance(name, str) and name.strip():
        product["name"] = name.strip()
    for field in CATALOG_FIELDS:
        value = payload.get(field)
        if isinstance(value, (str, int, float, bool)):
            product[field] = value
    tags = payload.get("tags")
    if isinstance(tags, list):
        product["tags"] = [tag for tag in tags if isinstance(tag, str)]
    return product


mcp = FastMCP(
    name="product-mcp-server",
    host=_get_mcp_host(),
    port=_get_mcp_port(),
)


@mcp.tool()
async def list_products(
    limit: int = 20,
    offset: int = 0,
    query: str | None = None,
    include_discontinued: bool = False,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "limit": max(1, int(limit)),
        "offset": max(0, int(offset)),
    }
    if query and query.strip():
        params["q"] = query.strip()
    if include_discontinued:
        params["include_discontinued"] = True

    result = await fetch_from_product_api("/products", params=params)
    if not result.get("ok"):
        return result

    products, pagination = _extract_products_list(result.get("data"))
    catalog = [product for item in products if (product := _catalog_product(item)) is not None]
    return {
        "ok": True,
        "count": len(catalog),
        "products": catalog,
        **pagination,
    }


@mcp.tool()
async def get_product_details(product_id: str) -> dict[str, Any]:
    if not isinstance(product_id, str) or not product_id.strip():
        return {
            "ok": False,
            "error_code": "INVALID_PRODUCT_ID",
            "message": "product_id must be a non-empty string.",
        }

    cleaned_id = product_id.strip()
    result = await fetch_from_product_api(f"/products/{quote(cleaned_id, safe='')}")
    if not result.get("ok"):
        error_payload = dict(result)
        if error_payload.get("error_code") == "PRODUCT_NOT_FOUND":
            error_payload["product_id"] = cleaned_id
            error_payload["message"] = f"Product '{cleaned_id}' was not found in Product API."
        return error_payload

    product = _catalog_product(result.get("data"))
    if product is None:
        return {
            "ok": False,
            "error_code": "INVALID_PRODUCT_API_RESPONSE",
            "message": "Product API did not return a product ID or SKU.",
        }
    return {
        "ok": True,
        "product_id": cleaned_id,
        "product": product,
    }


@mcp.tool()
async def get_product_names(product_ids: list[str]) -> dict[str, Any]:
    """Look up catalog names for inventory product IDs. Returns only matched IDs and names."""
    pending = {product_id.strip() for product_id in product_ids if product_id.strip()}
    names: dict[str, str] = {}

    if len(pending) > 1:
        catalog = await list_products(limit=100, include_discontinued=True)
        if not catalog.get("ok"):
            return catalog
        for product in catalog["products"]:
            if product["product_id"] in pending and "name" in product:
                names[product["product_id"]] = product["name"]
        pending.difference_update(names)

    semaphore = asyncio.Semaphore(8)

    async def lookup(product_id: str) -> None:
        async with semaphore:
            result = await get_product_details(product_id)
        product = result.get("product")
        if product and product["product_id"].casefold() == product_id.casefold() and "name" in product:
            names[product_id] = product["name"]

    await asyncio.gather(*(lookup(product_id) for product_id in pending))
    return {"ok": True, "names": names}


if __name__ == "__main__":
    mcp.run(transport=_get_mcp_transport())

                names[product["product_id"]] = product["name"]
        pending.difference_update(names)

    semaphore = asyncio.Semaphore(8)

    async def lookup(product_id: str) -> None:
        async with semaphore:
            result = await get_product_details(product_id)
        product = result.get("product")
        if product and product["product_id"].casefold() == product_id.casefold() and "name" in product:
            names[product_id] = product["name"]

    await asyncio.gather(*(lookup(product_id) for product_id in pending))
    return {"ok": True, "names": names}


if __name__ == "__main__":
    mcp.run(transport=_get_mcp_transport())
