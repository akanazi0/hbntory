# Product MCP Server

Read-only Model Context Protocol (MCP) server acting as a bridge between the AI system and the external Product API.

## Exposed MCP Tools

1. **`list_products(limit: int = 20, offset: int = 0, query: str | None = None)`**
   - Fetches available products from the external Product API (`GET {PRODUCT_API_URL}{PRODUCT_API_PREFIX}/products`).
   - Passes an optional name or SKU search as the supplier's `q` parameter.
   - Normalizes pagination inputs (`limit >= 1`, `offset >= 0`).
   - Returns structured data: `ok`, `count`, `products`, and pagination metadata (`limit`, `offset`, `total`).

2. **`get_product_details(product_id: str)`**
   - Fetches details for a single product (`GET {PRODUCT_API_URL}{PRODUCT_API_PREFIX}/products/{product_id}`).
   - Validates that `product_id` is a non-empty string before making an HTTP request.
   - Returns structured data: `ok`, `product_id`, and `product`.

## Configuration (Environment Variables)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `PRODUCT_API_URL` | `http://localhost:5001` | Base URL of the external Product API |
| `PRODUCT_API_PREFIX` | `/api/v1` | API route prefix |
| `PRODUCT_API_TIMEOUT` | `5.0` | HTTP request timeout in seconds |
| `MCP_HOST` | `0.0.0.0` | Host binding for HTTP/SSE transport |
| `MCP_PORT` | `8002` | Port binding for HTTP/SSE transport |
| `MCP_TRANSPORT` | `streamable-http` | MCP transport mode (`streamable-http`, `sse`, or `stdio`) |

## Error Handling Strategy

The server never fails silently or leaks raw stack traces to the AI model. All failures return a structured payload (`ok: false`) with an explicit `error_code` and a human-readable `message`:

- **`INVALID_PRODUCT_ID`**: Raised locally when `product_id` is empty or whitespace-only.
- **`PRODUCT_NOT_FOUND`**: Returned when the Product API responds with HTTP `404`.
- **`PRODUCT_API_HTTP_ERROR`**: Returned when the Product API responds with any other `4xx`/`5xx` HTTP error.
- **`PRODUCT_API_TIMEOUT`**: Returned when the Product API exceeds `PRODUCT_API_TIMEOUT`.
- **`PRODUCT_API_CONNECTION_ERROR`**: Returned when the Product API is unreachable or refuses connections.
- **`INVALID_PRODUCT_API_RESPONSE`**: Returned when the Product API response body is not valid JSON.

## Manual Testing & Verification

Start the MCP server:

```bash
pip install -r requirements.txt
python server.py
```

### Verification Scenarios

1. **Product listing works (`list_products`)**:
   - **Action**: Call `list_products(limit=5, offset=0)` while the Product API is running.
   - **Expected Output**: `{"ok": true, "count": 5, "products": [...], ...}`.

2. **Product detail lookup works (`get_product_details`)**:
   - **Action**: Call `get_product_details(product_id="<valid_product_id>")` using an ID returned by `list_products`.
   - **Expected Output**: `{"ok": true, "product_id": "<valid_product_id>", "product": {...}}`.

3. **Invalid product identifiers are handled cleanly**:
   - **Action A**: Call `get_product_details(product_id="")`.
   - **Expected Output A**: `{"ok": false, "error_code": "INVALID_PRODUCT_ID", "message": "..."}`.
   - **Action B**: Call `get_product_details(product_id="non-existent-99999")`.
   - **Expected Output B**: `{"ok": false, "error_code": "PRODUCT_NOT_FOUND", "product_id": "non-existent-99999", "message": "..."}`.

4. **Product API failures are handled clearly**:
   - **Action**: Stop the external Product API service (or set `PRODUCT_API_URL=http://127.0.0.1:59999`) and call `list_products()`.
   - **Expected Output**: `{"ok": false, "error_code": "PRODUCT_API_CONNECTION_ERROR", "message": "..."}` (or `"PRODUCT_API_TIMEOUT"` on timeout).
