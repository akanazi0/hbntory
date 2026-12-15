import os
from pathlib import Path


def load_local_env(env_path: str = ".env") -> None:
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


def get_strata_base_url() -> str:
    return os.getenv("STRATA_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/")


def get_strata_api_key() -> str:
    return os.getenv("STRATA_API_KEY", "").strip()


def get_strata_model() -> str:
    return os.getenv("STRATA_MODEL", "inkling-2-mini-sq-15").strip()


def get_mcp_server_url() -> str:
    return (
        os.getenv("MCP_SERVER_URL")
        or os.getenv("PRODUCT_MCP_URL")
        or os.getenv("DEFAULT_MCP_SERVER_URL", "http://localhost:8002/mcp")
    ).strip()


def get_max_tool_rounds() -> int:
    raw_rounds = os.getenv("MAX_TOOL_ROUNDS", "5")
    try:
        return max(1, int(raw_rounds))
    except ValueError:
        return 5