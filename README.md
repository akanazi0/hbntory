# HBntory

HBntory is a multi-branch inventory system. Customers ask questions in **English or Arabic** to check stock or find a branch that can fill their shopping list. No sign-in is required. Branch staff update quantities in the Backoffice, and admins manage branches and staff assignments.

> Which branch can fulfill my shopping list of 3 units of HB-LAP-1001 and 2 units of HB-MON-2101?

With the [demo inventory](backoffice/app/database/seed.py), **Riyadh** can fill the order. It has 12 laptops and 6 monitors. Jeddah has enough laptops but only one monitor, and Dammam has no laptops.

[How it works](#how-it-works) · [AWS architecture](#proposed-aws-architecture) · [Quick start](#quick-start) · [Demo](#try-the-demo) · [Tests](#tests)

## How it works

**Customer questions** start in [Client Web](client_web/). Nginx forwards `POST /query` to the [AI Query Service](ai_service/), which uses an OpenAI-compatible model to select tools for the question.

- **Stock and locations** come from read-only SQLAlchemy queries against PostgreSQL.
- **Product names, descriptions and prices** come from the supplier API through the [Product MCP Server](product_mcp_server/). The AI service calls its tools over the Model Context Protocol (MCP).

The AI service matches supplier SKUs to branch quantities and returns the answer with a trace of the tools used. Client Web displays Arabic replies right to left and lets customers copy an answer or start a new chat.

**Stock updates** start in the [Backoffice](backoffice/). Staff can change quantities only at their assigned branch. Backoffice verifies new SKUs directly with the supplier and rejects deductions that would make stock negative. The next customer query reads the updated quantity from PostgreSQL.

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

## Proposed AWS architecture

The project currently uses [Docker Compose](docker-compose.yml). On AWS, each container would run as a separate **AWS App Runner** service. This would let the team deploy and [scale AI Query independently](https://docs.aws.amazon.com/apprunner/latest/dg/manage-autoscaling.html) as customer traffic grows. **Amazon RDS for PostgreSQL** would hold users, branches and stock. The supplier catalog and model endpoint would remain external.

![Proposed AWS App Runner architecture. Client Web sends questions to AI Query, which reads RDS, calls the model and looks up supplier data through Product MCP. Backoffice writes to RDS and checks the supplier directly.](docs/Service%20Diagram/aws-app-runner.svg)

The blue arrows follow a customer question. The green arrows follow staff actions. Both paths use the same inventory, and only Backoffice can change it.

- **Traffic.** Client Web and Backoffice serve browsers over HTTPS. AI Query and Product MCP use [private App Runner endpoints](https://docs.aws.amazon.com/apprunner/latest/dg/network-pl.html). A [VPC connector](https://docs.aws.amazon.com/apprunner/latest/dg/network-vpc.html) lets the application reach private services and RDS.
- **Deployment.** App Runner pulls the four images from [Amazon ECR](https://docs.aws.amazon.com/apprunner/latest/dg/service-source-image.html). Each service receives only the credentials it needs from [AWS Secrets Manager](https://docs.aws.amazon.com/apprunner/latest/dg/env-variable.html). Deployment and application logs go to [Amazon CloudWatch Logs](https://docs.aws.amazon.com/apprunner/latest/dg/monitor-cwl.html).

[View the full diagram](docs/Service%20Diagram/aws-app-runner.svg) · [Service connections and changes needed for AWS](docs/doc.md#app-runner-deployment-plan) · [Database schema](docs/doc.md#database-schema)

> [AWS limits App Runner to existing customers](https://docs.aws.amazon.com/apprunner/latest/dg/apprunner-availability-change.html) and recommends Amazon ECS Express Mode for new customers.

## Quick start

Use Docker with the Compose plugin. Run the commands from the repository root. You need a reachable PostgreSQL database, a supplier API and an OpenAI-compatible endpoint that supports tool calls.

### 1. Configure the services

Compose loads **one root `.env`** for Backoffice, AI Query and Product MCP. If you already have this file, keep your values. Otherwise, create it from this example and replace the placeholders.

```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@DB_HOST:5432/hbntory
JWT_SECRET_KEY=REPLACE_WITH_A_RANDOM_SIGNING_SECRET

STRATA_BASE_URL=https://model.example.com/v1
STRATA_API_KEY=REPLACE_WITH_YOUR_API_KEY
STRATA_MODEL=REPLACE_WITH_YOUR_MODEL_ID

PRODUCT_API_URL=https://supplier.example.com
PRODUCT_API_PREFIX=/api/v1
PRODUCT_API_TIMEOUT=5.0

MCP_SERVER_URL=http://product_mcp_server:8002/mcp
MCP_HOST=0.0.0.0
MCP_PORT=8002
MCP_TRANSPORT=streamable-http
```

Keep `.env` private. Both Python APIs currently read `DATABASE_URL`. Backoffice creates missing tables on startup, so the database account needs permission to create them. The supplier and model URLs must be reachable from inside Docker.

### 2. Enable local browser access

The checked-in Compose file uses the external `dokploy-network` network and publishes no host ports. For local development, add the following to `docker-compose.override.yml` at the repository root. This exposes the services only on your machine.

```yaml
services:
  client_web:
    ports: ["127.0.0.1:8001:80"]
  backoffice:
    ports: ["127.0.0.1:8010:8000"]
  product_mcp_server:
    ports: ["127.0.0.1:8002:8002"]
  ai_service:
    ports: ["127.0.0.1:8003:8003"]
```

### 3. Start the application

```bash
docker network inspect dokploy-network >/dev/null 2>&1 || docker network create dokploy-network
docker compose up -d --build --wait
docker compose ps
```

| Service | Open or check locally |
| --- | --- |
| Client Web | [Customer chat](http://localhost:8001/) |
| Backoffice | [Staff login](http://localhost:8010/backoffice/web/login/) · [API docs](http://localhost:8010/docs) · [Health](http://localhost:8010/health) |
| AI Query Service | [API docs](http://localhost:8003/docs) · [Health](http://localhost:8003/health) |
| Product MCP Server | Connect a Streamable HTTP client to `http://localhost:8002/mcp` and call `list_products` with `limit: 1`. |

To start one service and its dependencies, append its Compose name to the startup command, for example `docker compose up -d --build --wait client_web`. Use `docker compose logs -f ai_service product_mcp_server` to inspect a query failure. Run `docker compose down` to stop the containers. PostgreSQL runs separately.

## Try the demo

### Load sample inventory

Use a **development database** for this step. The seed script writes to the database selected by `DATABASE_URL`.

```bash
docker compose exec -T backoffice python -m app.database.seed
```

The [seed script](backoffice/app/database/seed.py) adds missing branches, accounts and stock rows for the demo catalog. It preserves existing quantities. On a fresh database, it creates `admin`, `riyadh_staff`, `jeddah_staff` and `dammam_staff`. Save the passwords printed for newly created accounts. You can also set `SEED_ADMIN_PASSWORD` and `SEED_STAFF_PASSWORD` in the container environment before seeding (8–50 characters each).

### Ask a question

Open [Client Web](http://localhost:8001/). These examples use the original demo quantities and assume the supplier serves the matching SKUs.

| Question | Expected result |
| --- | --- |
| كم مخزون HB-LAP-1001 في فرع الرياض؟ | 12 units in Riyadh |
| Which branches have stock of HB-LAP-1001? | Riyadh has 12 and Jeddah has 5. Dammam has 0. |
| Check my shopping list with 3 units of HB-LAP-1001 and 2 units of HB-MON-2101. | Riyadh can supply both items. |
| Can one branch fulfill a shopping list of 1 HB-CAM-5101 and 1 HB-MIC-5201? | The camera is in Jeddah and the microphone is in Dammam. |

You can also send a request through the same proxy used by the browser.

```bash
curl -fsS http://localhost:8001/query \
  -H 'Content-Type: application/json' \
  -d '{"question":"Which branches have stock of HB-LAP-1001?"}'
```

### Verify a stock update

Sign in to [Backoffice](http://localhost:8010/backoffice/web/login/) as `riyadh_staff` and reduce `HB-LAP-1001` by two. Repeat the question above. The Riyadh count should change from **12 to 10**, while the other branches stay the same. Inspect `tool_calls` in the JSON response to see which inventory tool ran. Add the two units back to reset the demo.

## Tests

Run the Backoffice tests in a Python virtual environment. They use in-memory SQLite and a simulated supplier API.

```bash
cd backoffice
python -m pip install -r requirements.txt pytest
python -m pytest
```

## Main technical decisions

- FastAPI provides REST endpoints and generated Swagger documentation. Both interfaces use plain JavaScript, which keeps the development setup independent of Node.js.
- Backoffice uses JWT authentication, hashed passwords, and server-side role checks. Branch users can manage the stock of their assigned branch.
- The deployed PostgreSQL database stores inventory by branch, supplier SKU, and quantity. The external supplier remains the source of product metadata.
- The AI service uses read-only ORM tools for branch and stock queries and Streamable HTTP MCP tools for catalog lookup.
- Questions and answers use JSON through a same-origin proxy. The interface renders each answer after it returns.

## Limitations

- Questions are independent. Include the branch, product name or SKU again in follow-up questions.
- The classifier uses keywords. Unusual phrasing can require a more explicit question.
- Supported questions need a working model endpoint. If MCP or the supplier is unavailable, the AI service can still look up stock by SKU, but product names and prices may be unavailable.

## Optional features implemented

- English and Arabic queries, including right-to-left rendering for Arabic replies.
- Branch lookup by name or city, with branch choices when a location matches multiple branches.
- Shopping-list checks that compare quantities and identify which branches can fulfill the list.
- Copy-answer and new-chat controls in the public interface.

## [Contributors](https://github.com/akanazi0/hbntory/graphs/contributors)

<table>
  <tr>
    <td align="center" width="200">
      <a href="https://github.com/akanazi0">
        <img src="https://avatars.githubusercontent.com/u/144107916?v=4&amp;s=192" width="96" height="96" alt="Abdulelah Alanazi on GitHub" />
      </a><br />
      <strong>Abdulelah Alanazi</strong><br />
      <a href="https://github.com/akanazi0">@akanazi0</a>
    </td>
    <td align="center" width="200">
      <a href="https://github.com/HassanMBaragbah">
        <img src="https://avatars.githubusercontent.com/u/60675118?v=4&amp;s=192" width="96" height="96" alt="Hassan Baragbah on GitHub" />
      </a><br />
      <strong>Hassan Baragbah</strong><br />
      <a href="https://github.com/HassanMBaragbah">@HassanMBaragbah</a>
    </td>
    <td align="center" width="200">
      <a href="https://github.com/yaserbr">
        <img src="https://avatars.githubusercontent.com/u/206952574?v=4&amp;s=192" width="96" height="96" alt="Yaser Alrashid on GitHub" />
      </a><br />
      <strong>Yaser Alrashid</strong><br />
      <a href="https://github.com/yaserbr">@yaserbr</a>
    </td>
  </tr>
</table>
