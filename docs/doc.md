# HBntory

## 1. System Architecture

HBntory consists of the following components:

### Backoffice Service
Responsible for internal operations:
- User authentication and role-based access control.
- Admin user management and branch assignments.
- Stock management for common users within their assigned branches.
- Preventing unauthorized access and negative stock quantities.
- Providing REST API endpoints for the Backoffice frontend.

### AI Query Service – Supported Question Types & Endpoint

- **Client Endpoint:** `POST /query` over **REST** (request/response JSON; WebSockets are not used).
- **Supported Question Types (`question_type`):**
  - `product_catalog`: Product catalog listings and search queries via MCP.
  - `product_details`: Detailed product metadata and lookup by SKU/ID via MCP.
  - `branch_stock`: Branch-specific and cross-branch stock queries via read-only ORM tools.
  - `shopping_list`: Evaluating item availability across branches via read-only ORM tools.
  - `unsupported`: Requests outside supported catalog/stock capabilities return a clear message without fabricating data.

### Product MCP Server
Provides tools for the AI agent to access:
- Product information from the external Product API.
- Stock quantities from the local database.

### Web Interfaces
- **Backoffice:** Internal interface for admins and employees.
- **Client Web:** Public interface where customers can ask questions without authentication.

### Database and External API

We will use PostgreSQL to store:
- Users and password hashes.
- Branches.
- Stock quantities and external product IDs.

The external Product API provides:
- Product names and descriptions.
- Prices and images.
- Other product details.

Product details will not be duplicated in our local database.

## 2. Service Diagram

```mermaid
flowchart LR
    External["External API<br/>Docker"]
    DB["Database"]
    Web["Web Page<br/>Admin-User"]
    Backoffice["Backoffice<br/>Back-end"]
    MCP["MCP Server"]
    AI["AI Query<br/>SQLAlchemy"]
    Guest["Guest Page"]

    Web --- Backoffice
    DB --- Backoffice
    DB --- MCP
    External --- MCP
    MCP --- AI
    AI --- Guest

    style External stroke-dasharray: 5 5
```
## 3. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    BRANCHES ||--o{ STOCK : "holds inventory"
    BRANCHES |o--o{ USERS : "has employees"

    BRANCHES {
        int id PK
        varchar name
        varchar location
        timestamp created_at
    }

    STOCK {
        int id PK
        int branch_id FK
        string product_id "External API identifier"
        int quantity "Default 0, minimum 0"
        timestamp created_at
    }

    USERS {
        int id PK
        varchar username UK
        varchar password_hash
        enum role "admin or employee"
        int branch_id FK "Nullable for admin"
        boolean is_active "Default true"
        timestamp created_at
    }
```
## 4. Communication Decisions

### 1. Backoffice – REST API + CSR

We selected REST API with Client-Side Rendering (HTML, CSS, and JavaScript).

- **Benefit:** Separates the frontend from the backend, making the interface more flexible and interactive.
- **Trade-off:** Requires JavaScript to handle API requests and render the user interface.

### 2. Client Web – REST API

We selected REST API for communication between the Client Web Interface and the AI Query Service.

- **Benefit:** Simple request-response communication that fits independent customer questions.
- **Trade-off:** Does not provide built-in real-time response streaming.

### 3. AI Query Service – MCP Streamable HTTP

We selected Streamable HTTP for communication between the AI Query Service and the MCP Server.

- **Benefit:** Provides standardized communication between independent services.
- **Trade-off:** Requires network configuration and both services to be available.

## 5. Minimum Viable Product (MVP)

### What We Will Implement First

1. PostgreSQL database and Docker Compose setup.
2. Backoffice authentication and role-based permissions.
3. Admin user management and branch assignments.
4. Branch-specific stock management.
5. External Product API integration.
6. Product and stock MCP tools.
7. AI agent integration.
8. Public Client Web Interface connected through REST.
9. Integration and testing of all services.


## 6. Security

- Store passwords using secure hashing.
- Enforce authentication and authorization on the backend.
- Restrict common users to their assigned branches.
- Prevent negative stock quantities.
- Give the AI agent read-only access to stock information.
- Do not allow arbitrary SQL execution by the AI agent.

## 7. Summary

The architecture separates internal inventory management from public AI queries. It uses FastAPI, PostgreSQL, SQLAlchemy, Google ADK, FastMCP, and Docker Compose.

The MVP focuses on completing all mandatory requirements with a simple and maintainable architecture.