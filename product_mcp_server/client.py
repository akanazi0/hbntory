import os
from pathlib import Path
from typing import Any
import httpx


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


def get_product_api_base_url() -> str:
    return os.getenv("PRODUCT_API_URL", "").strip().rstrip("/")


def get_product_api_prefix() -> str:
    prefix = os.getenv("PRODUCT_API_PREFIX", "").strip()
    if not prefix or prefix == "/":
        return ""
    return "/" + prefix.strip("/")


def get_request_timeout() -> float:
    raw_timeout = os.getenv("PRODUCT_API_TIMEOUT", "").strip()
    if not raw_timeout:
        raise ValueError("PRODUCT_API_TIMEOUT is not configured.")
    return max(0.1, float(raw_timeout))


async def fetch_from_product_api(
    path: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    base_url = get_product_api_base_url()
    if not base_url:
        return {
            "ok": False,
            "error_code": "PRODUCT_API_NOT_CONFIGURED",
            "message": "PRODUCT_API_URL is not configured.",
        }

    prefix = get_product_api_prefix()
    clean_path = "/" + path.lstrip("/")
    timeout = get_request_timeout()
    url = f"{base_url}{prefix}{clean_path}"

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url, params=params)
    except httpx.TimeoutException:
        return {
            "ok": False,
            "error_code": "PRODUCT_API_TIMEOUT",
            "message": f"Product API timed out after {timeout}s while requesting {url}.",
        }
    except httpx.RequestError as exc:
        return {
            "ok": False,
            "error_code": "PRODUCT_API_CONNECTION_ERROR",
            "message": f"Failed to connect to Product API at {url}: {exc}",
        }

    if response.status_code == 404:
        return {
            "ok": False,
            "error_code": "PRODUCT_NOT_FOUND",
            "status_code": 404,
            "message": f"Resource not found in Product API at {prefix}{clean_path}.",
        }

    if response.status_code >= 400:
        return {
            "ok": False,
            "error_code": "PRODUCT_API_HTTP_ERROR",
            "status_code": response.status_code,
            "message": f"Product API returned HTTP {response.status_code} for {prefix}{clean_path}.",
        }

    try:
        payload = response.json()
    except ValueError:
        return {
            "ok": False,
            "error_code": "INVALID_PRODUCT_API_RESPONSE",
            "status_code": response.status_code,
            "message": "Product API returned invalid JSON.",
        }

    return {
        "ok": True,
        "data": payload,
    }