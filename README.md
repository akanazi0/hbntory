# HBntory

HBntory is a multi-branch inventory system. Staff use the Backoffice to manage branch stock, and admins manage users and branches. The public Client Web lets anyone ask about the supplier catalog, branch locations, stock quantities, and shopping lists in English or Arabic.

## Team members

- Abdulelah Alanazi
- Hassan Baragbah
- Yaser Alrashid

## Quick start

Install Docker with Docker Compose v2 and start the Docker engine. Run the commands below from the HBntory repository root.

1. Configure the original deployed PostgreSQL connection in `backoffice/.env` and `ai_service/.env`. Add the team-provided inference settings, external supplier settings, and JWT signing secret to the files listed below.
2. Build and start the four HBntory services. Both the Backoffice and AI Query Service use the existing PostgreSQL deployment.

   ```bash
   docker compose up -d --build --wait
   ```

3. Open [Client Web](http://localhost:8001/) or [Backoffice](http://localhost:8010/backoffice/web/login/).

If a host port is already allocated, set the corresponding `HBNTORY_BACKOFFICE_PORT`, `HBNTORY_CLIENT_PORT`, `HBNTORY_MCP_PORT`, or `HBNTORY_AI_PORT` in the repository root `.env` and run the same Compose command. The internal service ports stay fixed. Run `docker compose ps` to see the published ports.

### Configuration

| File | Setting | Value |
| --- | --- | --- |
| `ai_service/.env` | `STRATA_BASE_URL` | Team-provided OpenAI-compatible inference endpoint, including `/v1` if required by the provider. |
| `ai_service/.env` | `STRATA_API_KEY` | Team-provided credential for that endpoint. |
| `ai_service/.env` | `STRATA_MODEL` | Model identifier. The example uses `inkling-2-mini-sq-15`. |
| `backoffice/.env` | `DATABASE_URL` | Private connection URL for the deployed PostgreSQL database, with permission to manage stock. |
| `ai_service/.env` | `STOCK_DATABASE_URL` | Connection URL for the same PostgreSQL database. Use a read-only database user when available. |
| `backoffice/.env` | `JWT_SECRET_KEY` | Private JWT signing secret. |
| Root `.env` | `HBNTORY_MCP_SERVER_URL` | Optional remote MCP URL, including `/mcp`. Compose defaults to the bundled MCP service. |
| `product_mcp_server/.env` | `PRODUCT_API_URL` | Base URL of the independently hosted supplier API, including its port. |
| `product_mcp_server/.env` | `PRODUCT_API_PREFIX` | Supplier route prefix, normally `/api/v1`. |

Keep `.env` files private. Use the team network or VPN if the supplied inference, MCP, or catalog endpoints require it. URLs used by the services must be reachable from Docker containers.

The supplier API is hosted separately. Product MCP Server is the only service that accesses it, over HTTP using the URL in `product_mcp_server/.env`. Backoffice does not connect to the supplier API. Model responses use the configured inference endpoint.

## Architecture

| Component | Responsibility |
| --- | --- |
| Backoffice | FastAPI serves the staff UI and REST API. SQLAlchemy manages users, branches, and inventory. |
| Client Web | Plain HTML, CSS, and JavaScript. Nginx serves the UI and forwards `POST /query` to the AI Query Service on the same origin. |
| AI Query Service | FastAPI coordinates model tool calls. It reads branch locations and stock from the shared database and calls MCP for product metadata. |
| Product MCP Server | FastMCP exposes read-only supplier catalog tools over Streamable HTTP. |
| External Supplier Product API | Supplies names, descriptions, prices, and identifiers from a separately hosted service. |
| Deployed PostgreSQL | Stores users, branches, and stock. Backoffice updates the inventory and AI stock tools query the same database. |

```mermaid
flowchart TD
    Chat[Client Web] --> AI[AI Query Service]
    Staff[Backoffice Web] --> Backoffice[Backoffice API]
    AI --> Model[Inference Endpoint]
    AI --> MCP[Product MCP Server]
    MCP --> Catalog[Supplier Product API]
    Backoffice --> DB[(Deployed PostgreSQL)]
    AI --> DB
```

## Run and inspect each service

After configuring the environment files, run the matching command from the repository root. Compose starts dependencies for the selected service.

| Service | Start command | Check or open |
| --- | --- | --- |
| Backoffice | `docker compose up -d --build --wait backoffice` | [Login](http://localhost:8010/backoffice/web/login/), [Swagger](http://localhost:8010/docs), [health](http://localhost:8010/health) |
| Client Web | `docker compose up -d --build --wait client_web` | [Client Web](http://localhost:8001/) |
| Product MCP Server | `docker compose up -d --build --wait product_mcp_server` | Connect a Streamable HTTP MCP client to `http://localhost:8002/mcp`. Invoke `list_products` with `limit: 1`. |
| AI Query Service | `docker compose up -d --build --wait ai_service` | [Swagger](http://localhost:8003/docs), [health](http://localhost:8003/health), `POST /query` |

Use `docker compose ps` to check service status and `docker compose logs -f ai_service product_mcp_server` to inspect query failures. Use `docker compose down` to stop the local containers. The deployed database runs separately.

## Initialize the database

Backoffice creates missing tables on startup. Load the demo data with the seed script. It is idempotent, so running it again only adds what is missing.

```bash
docker compose exec -T \
  -e SEED_ADMIN_PASSWORD="$ADMIN_PASSWORD" -e SEED_STAFF_PASSWORD="$STAFF_PASSWORD" \
  backoffice python -m app.database.seed
```

The seed creates:

- Branches in Riyadh, Jeddah, and Dammam. An existing branch in the same city is reused.
- An `admin` account, unless an active admin already exists, and one staff user per branch: `riyadh_staff`, `jeddah_staff`, and `dammam_staff`.
- Stock for the 40 SKUs served by the External Product API. Only the SKU, branch, and quantity are stored.

Passwords come from `SEED_ADMIN_PASSWORD` and `SEED_STAFF_PASSWORD` (8–50 characters). If one is missing, the script generates a random password and prints it once. Only bcrypt hashes are stored.

Add `--remove-unknown` to delete stock rows whose `product_id` is not a Product API SKU.

The demo stock covers the main evaluation scenarios. Riyadh alone can fill 3 × `HB-LAP-1001` plus 2 × `HB-MON-2101`. `HB-CAM-5101` (Jeddah) plus `HB-MIC-5201` (Dammam) needs two branches. `HB-OLD-1301`, `HB-TAB-1702`, and `HB-LGT-1801` have no stock anywhere.

## Run the Backoffice tests

```bash
cd backoffice
pip install -r requirements.txt pytest
pytest
```

The tests use a temporary in-memory SQLite database, so they do not touch the real database.

## Use the Backoffice

Open [Backoffice login](http://localhost:8010/backoffice/web/login/) with an account provisioned for the deployment.

| Role | What to evaluate |
| --- | --- |
| Admin | Open users and branches. Create a branch and assign an employee. |
| Branch user | View and adjust stock in the assigned branch. A quantity below zero is rejected. |

## Use the Client Web Interface

Open [Client Web](http://localhost:8001/), enter a question, and press **Send**. For evaluation, try these questions when the external API serves the relevant SKUs and stock exists in the deployed database.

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
- The deployed PostgreSQL database stores inventory by branch, supplier SKU, and quantity. The external supplier remains the source of product metadata.
- The AI service uses read-only ORM tools for branch and stock queries and Streamable HTTP MCP tools for catalog lookup.
- Questions and answers use JSON through a same-origin proxy. The interface renders each answer after it returns.

## Known limitations

- Model answers require a reachable inference endpoint and valid credentials. Catalog enrichment requires a reachable Product API through MCP.
- Each chat message is sent as a separate request. Include the branch name, product name, or SKU again in follow-up questions when needed.
- The service uses keyword-based intent detection. Unusual phrasings can require a more explicit question. Model output can vary.
- The Compose services expose local loopback ports. Evaluation requires access to the team’s PostgreSQL deployment and an account provisioned there.

## Optional features implemented

- English and Arabic queries, including right-to-left rendering for Arabic replies.
- Branch lookup by name or city, with branch choices when a location matches multiple branches.
- Shopping-list checks that compare quantities and identify which branches can fulfill the list.
- Copy-answer and new-chat controls in the public interface.
