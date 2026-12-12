# HBntory

HBntory is a multi-branch inventory system. Staff use the Backoffice to manage branch stock, and admins manage users and branches. The public Client Web lets anyone ask about the supplier catalog, branch locations, stock quantities, and shopping lists in English or Arabic.

## Team members

- Abdulelah Alanazi
- Hassan Baragbah
- Yaser Alrashid

## Quick start

Install Docker with Docker Compose v2 and start the Docker engine. Run the commands below from the HBntory repository root. Bash is required. On Windows, use WSL with Docker integration.

1. Put the team-provided configuration files in `ai_service/.env` and `product_mcp_server/.env`. If you received individual values, copy the matching `.env.example` files and set the values described below. The launcher creates `backoffice/.env` with a random development JWT secret if the file is missing.
2. Start the app and initialize the local database with one command.

   ```bash
   bash start.sh
   ```

3. Open [Client Web](http://localhost:8001/) or [Backoffice](http://localhost:8000/backoffice/web/login/).

If a port is already allocated, run `bash start.sh --auto-ports` and open the URLs printed by the launcher. Add `--local-catalog` if you are running the supplied catalog. To change only the Backoffice port, run `HBNTORY_BACKOFFICE_PORT=8010 bash start.sh`. The service table below shows the default ports.

### Configuration

| File | Setting | Value |
| --- | --- | --- |
| `ai_service/.env` | `STRATA_BASE_URL` | Team-provided OpenAI-compatible inference endpoint, including `/v1` if required by the provider. |
| `ai_service/.env` | `STRATA_API_KEY` | Team-provided credential for that endpoint. |
| `ai_service/.env` | `STRATA_MODEL` | Model identifier. The example uses `inkling-2-mini-sq-15`. |
| `ai_service/.env` | `MCP_SERVER_URL` | Optional remote MCP URL, including `/mcp`. When omitted, Compose uses the local MCP container. |
| `product_mcp_server/.env` | `PRODUCT_API_URL` | Supplier catalog base URL. For a supplier already running on the Docker host, use `http://host.docker.internal:5001`. |
| `product_mcp_server/.env` | `PRODUCT_API_PREFIX` | Supplier route prefix, normally `/api/v1`. |
| `backoffice/.env` | `JWT_SECRET_KEY` | Local signing secret. The launcher creates it if `backoffice/.env` is missing. |

Keep `.env` files private. Use the team network or VPN if the supplied inference, MCP, or catalog endpoints require it. URLs used by the services must be reachable from Docker containers.

### Run the supplied Product API locally

Place the unmodified `hbntory-products-api` asset folder next to this repository. Configure `ai_service/.env` as above and run the following command.

```bash
bash start.sh --local-catalog
```

For a different folder location, run `HBNTORY_CATALOG_DIR=/path/to/hbntory-products-api bash start.sh --local-catalog`. This mode routes Backoffice and MCP to the local supplier container and uses the local MCP server for AI tool calls. It uses the configured inference endpoint for model responses.

## Architecture

| Component | Responsibility |
| --- | --- |
| Backoffice | FastAPI serves the staff UI and REST API. SQLAlchemy manages users, branches, and inventory. |
| Client Web | Plain HTML, CSS, and JavaScript. Nginx serves the UI and forwards `POST /query` to the AI Query Service on the same origin. |
| AI Query Service | FastAPI coordinates model tool calls. It reads branch locations and stock from the shared database and calls MCP for product metadata. |
| Product MCP Server | FastMCP exposes read-only supplier catalog tools over Streamable HTTP. |
| Supplier Product API | Supplies names, descriptions, prices, and identifiers for products. |
| SQLite | A named Docker volume stores users, branches, and stock. Backoffice writes to it, and the AI service mounts it read-only. |

```mermaid
flowchart TD
    Chat[Client Web] --> AI[AI Query Service]
    Staff[Backoffice Web] --> Backoffice[Backoffice API]
    AI --> Model[Inference Endpoint]
    AI --> MCP[Product MCP Server]
    MCP --> Catalog[Supplier Product API]
    Backoffice --> Catalog
    Backoffice --> DB[(Shared SQLite)]
    AI --> DB
```

## Run and inspect each service

After configuring the environment files, run the matching command from the repository root. Compose starts dependencies for the selected service. When using the local supplier asset, add `-f docker-compose.yml -f docker-compose.catalog.yml` after `docker compose` to keep the same catalog configuration.

| Service | Start command | Check or open |
| --- | --- | --- |
| Backoffice | `docker compose up -d --build --wait backoffice` | [Login](http://localhost:8000/backoffice/web/login/), [Swagger](http://localhost:8000/docs), [health](http://localhost:8000/health) |
| Client Web | `docker compose up -d --build --wait client_web` | [Client Web](http://localhost:8001/) |
| Product MCP Server | `docker compose up -d --build --wait product_mcp_server` | Connect a Streamable HTTP MCP client to `http://localhost:8002/mcp`. Invoke `list_products` with `limit: 1`. |
| AI Query Service | `docker compose up -d --build --wait ai_service` | [Swagger](http://localhost:8003/docs), [health](http://localhost:8003/health), `POST /query` |
| Supplier Product API | `docker compose -f docker-compose.yml -f docker-compose.catalog.yml up -d --build --wait external-products-api` | [Health](http://localhost:5001/health), [catalog](http://localhost:5001/api/v1/products) |

Use `docker compose ps` to check service status and `docker compose logs -f ai_service product_mcp_server` to inspect query failures. Use `docker compose down` to stop the default stack and keep the database volume. For the local supplier mode, use `docker compose -f docker-compose.yml -f docker-compose.catalog.yml down`.

## Initialize the database

`start.sh` waits until Backoffice is healthy, then seeds the volume on its first launch. To initialize or restore missing sample records manually, run:

```bash
docker compose exec -T backoffice python -m app.database.seed
```

The sample database has a Main Branch in Riyadh and a Jeddah Branch in Jeddah. Their stock includes supplier SKUs `HB-LAP-1001`, `HB-MON-2101`, and `HB-KBD-4101`. Manual seeding adds missing rows and preserves the values of existing rows. The `hbntory-dev` Compose project uses its own database volume, so an older preview's test data stays in its original volume.

## Use the Backoffice

Open [Backoffice login](http://localhost:8000/backoffice/web/login/) and use one of the seeded development accounts.

| Role | Username | Password | What to test |
| --- | --- | --- | --- |
| Admin | `ADMIN` | `Admin123` | Open the users and branches sections. Create a branch and assign an employee. |
| Branch user | `USER` | `User123` | View and adjust quantities in Main Branch. Try reducing an item below zero to check validation. |

## Use the Client Web Interface

Open [Client Web](http://localhost:8001/), enter a question, and press **Send**. For evaluation, try these questions when using the supplied catalog and seed data.

- `Give me details about HB-LAP-1001.`
- `Which branches have stock of HB-LAP-1001?`
- `Check my shopping list: 3 units of HB-LAP-1001 and 2 units of HB-MON-2101.`
- `وين الفروع؟`
- `كم مخزون HB-LAP-1001 في فرع الرياض؟`

You can test the same request through the REST API with `curl`.

```bash
curl -fsS http://localhost:8001/query \
  -H 'Content-Type: application/json' \
  -d '{"question":"Which branches have stock of HB-LAP-1001?"}'
```

To verify the shared database, adjust `HB-LAP-1001` in the Backoffice and repeat the stock question. The Client Web should reflect the updated quantity. Check `tool_calls` in the API response to see which inventory tool ran.

## Main technical decisions

- FastAPI provides REST endpoints and generated Swagger documentation. Both interfaces use plain JavaScript, which keeps the development setup independent of Node.js.
- Backoffice uses JWT authentication, hashed passwords, and server-side role checks. Branch users can manage the stock of their assigned branch.
- SQLite in a shared named volume provides persistent storage for local evaluation. Stock rows reference supplier SKUs. The supplier remains the source of product metadata, and the database remains the source of quantities.
- The AI service uses read-only ORM tools for branch and stock queries and Streamable HTTP MCP tools for catalog lookup.
- Questions and answers use JSON through a same-origin proxy. The interface renders each answer after it returns.

## Known limitations

- Model answers require a reachable inference endpoint and valid credentials. Catalog enrichment requires a reachable Product API through MCP.
- Each chat message is sent as a separate request. Include the branch name, product name, or SKU again in follow-up questions when needed.
- The service uses keyword-based intent detection. Unusual phrasings can require a more explicit question. Model output can vary.
- Local development uses SQLite, loopback ports, and seeded accounts. The shipped launcher is for development and mentor evaluation.

## Optional features implemented

- English and Arabic queries, including right-to-left rendering for Arabic replies.
- Branch lookup by name or city, with branch choices when a location matches multiple branches.
- Shopping-list checks that compare quantities and identify which branches can fulfill the list.
- Copy-answer and new-chat controls in the public interface.
