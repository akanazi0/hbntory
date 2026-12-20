from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.core.config import settings


def product_exists(product_id: str) -> bool:
    """Ask the external Product API whether the product exists."""
    url = f"{settings.product_api_url}{settings.product_api_prefix}/products/{quote(product_id, safe='')}"
    try:
        response = httpx.get(url, timeout=5)
    except httpx.HTTPError:
        raise HTTPException(503, "Product service unavailable") from None
    if response.status_code == 404:
        return False
    if response.status_code != 200:
        raise HTTPException(503, "Product service unavailable")
    try:
        # The API matches IDs case-insensitively, so compare the returned sku exactly.
        return response.json().get("sku") == product_id
    except ValueError:
        raise HTTPException(503, "Product service unavailable") from None


def get_products() -> list[dict]:
    """Return all products from the external Product API, page by page."""
    url = f"{settings.product_api_url}{settings.product_api_prefix}/products"
    products = []
    while True:
        try:
            response = httpx.get(url, params={"limit": 100, "offset": len(products)}, timeout=5)
            response.raise_for_status()
            page = response.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, "Product service unavailable") from None
        products += page["results"]
        if not page["results"] or len(products) >= page["count"]:
            return products
