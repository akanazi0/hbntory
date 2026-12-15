from collections.abc import Iterator
from typing import Any

from mcp import ClientSession

from hbntory.ai_service.app.tools.catalog_client import call_catalog_tool


def iter_stock_products(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        if isinstance(value.get("product_id"), str) and "name" not in value:
            yield value
        for item in value.values():
            yield from iter_stock_products(item)
    elif isinstance(value, list):
        for item in value:
            yield from iter_stock_products(item)


async def add_stock_product_names(session: ClientSession, stock: dict[str, Any]) -> None:
    if not stock.get("ok"):
        return
    products = list(iter_stock_products(stock))
    if not products:
        return

    try:
        result = await call_catalog_tool(
            session,
            "get_product_names",
            {"product_ids": sorted({item["product_id"] for item in products})},
        )
    except Exception:
        return

    names = result.get("names")
    if result.get("ok") and isinstance(names, dict):
        for product in products:
            name = names.get(product["product_id"])
            if isinstance(name, str) and name.strip():
                product["name"] = name