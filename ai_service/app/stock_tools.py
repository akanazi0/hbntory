import os
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import ForeignKey, String, create_engine, func, select
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

try:
    from app.database.models import Branch, Stock  # type: ignore[no-redef]
except ImportError:

    class _Base(DeclarativeBase):
        pass

    class Branch(_Base):  # type: ignore[no-redef]
        __tablename__ = "branches"

        id: Mapped[int] = mapped_column(primary_key=True)
        name: Mapped[str] = mapped_column(String(100), unique=True)
        location: Mapped[str] = mapped_column(String(255))

    class Stock(_Base):  # type: ignore[no-redef]
        __tablename__ = "stock"

        id: Mapped[int] = mapped_column(primary_key=True)
        branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
        product_id: Mapped[str] = mapped_column(String(64))
        quantity: Mapped[int] = mapped_column(default=0)


_ENGINE: Engine | None = None
_ENGINE_URL: str | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def _get_database_url() -> str | None:
    url = (
        os.getenv("STOCK_DATABASE_URL")
        or os.getenv("BACKOFFICE_DATABASE_URL")
        or os.getenv("DATABASE_URL")
    )
    if url and url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def require_deployed_stock_database() -> None:
    error = "Set STOCK_DATABASE_URL to the deployed PostgreSQL URL in ai_service/.env."
    database_url = _get_database_url()
    if not database_url:
        raise RuntimeError(error)
    try:
        url = make_url(database_url)
    except ArgumentError:
        raise RuntimeError(error) from None
    if url.get_backend_name() != "postgresql" or not url.host:
        raise RuntimeError(error)


def _get_session_factory() -> tuple[sessionmaker[Session] | None, str | None]:
    global _ENGINE, _ENGINE_URL, _SESSION_FACTORY

    db_url = _get_database_url()
    if not db_url:
        return None, "STOCK_DB_NOT_CONFIGURED"

    if _SESSION_FACTORY is None or _ENGINE_URL != db_url:
        if _ENGINE is not None:
            _ENGINE.dispose()
        connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
        engine = create_engine(
            db_url,
            connect_args=connect_args,
            pool_pre_ping=True,
            future=True,
        )
        _ENGINE = engine
        _ENGINE_URL = db_url
        _SESSION_FACTORY = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
            future=True,
        )

    return _SESSION_FACTORY, None


@contextmanager
def _get_session() -> Iterator[tuple[Session | None, str | None]]:
    factory, err = _get_session_factory()
    if factory is None:
        yield None, err
        return

    try:
        with factory() as session:
            yield session, None
    except Exception as exc:
        yield None, f"STOCK_DB_ERROR: {type(exc).__name__}"


def list_branches() -> dict[str, Any]:
    with _get_session() as (session, err):
        if session is None:
            return {
                "ok": False,
                "error_code": err,
                "message": "Unable to open ORM session for branch lookup.",
            }

        try:
            rows = session.execute(
                select(Branch.id, Branch.name, Branch.location).order_by(Branch.name, Branch.id)
            ).all()
        except Exception as exc:
            return {
                "ok": False,
                "error_code": f"ORM_QUERY_ERROR: {type(exc).__name__}",
                "message": "Failed to look up branch locations via ORM.",
            }

    return {
        "ok": True,
        "count": len(rows),
        "branches": [
            {"branch_id": branch_id, "branch_name": name, "location": location}
            for branch_id, name, location in rows
        ],
    }


def get_product_stock_across_branches(product_id: str) -> dict[str, Any]:
    clean_id = (product_id or "").strip()
    if not clean_id:
        return {
            "ok": False,
            "error_code": "INVALID_PRODUCT_ID",
            "product_id": product_id,
            "branches": [],
            "message": "product_id is required.",
        }

    with _get_session() as (session, err):
        if session is None:
            return {
                "ok": False,
                "error_code": err,
                "product_id": clean_id,
                "branches": [],
                "message": "Unable to open ORM session for stock query.",
            }

        try:
            stmt = (
                select(
                    Stock.branch_id,
                    Branch.name,
                    Branch.location,
                    Stock.product_id,
                    Stock.quantity,
                )
                .join(Branch, Branch.id == Stock.branch_id)
                .order_by(Stock.branch_id.asc())
            )
            rows = session.execute(stmt.where(Stock.product_id == clean_id)).all()
            if not rows:
                rows = session.execute(
                    stmt.where(func.lower(Stock.product_id) == clean_id.lower())
                ).all()
        except Exception as exc:
            return {
                "ok": False,
                "error_code": f"ORM_QUERY_ERROR: {type(exc).__name__}",
                "product_id": clean_id,
                "branches": [],
                "message": "Failed to query product stock across branches via ORM.",
            }

    branches = [
        {
            "branch_id": int(branch_id),
            "branch_name": str(branch_name),
            "location": str(location),
            "quantity": int(quantity or 0),
        }
        for branch_id, branch_name, location, _, quantity in rows
    ]

    return {
        "ok": True,
        "product_id": rows[0].product_id if rows else clean_id,
        "total_quantity": sum(b["quantity"] for b in branches),
        "branch_count": len(branches),
        "branches": branches,
    }


def get_branch_stock(
    branch_id: int | str | None = None,
    branch_name: str | None = None,
) -> dict[str, Any]:
    branch_query = select(Branch.id, Branch.name, Branch.location)
    reference: dict[str, int | str]
    lookup_name = None
    if branch_id is None and branch_name is not None:
        name = branch_name.strip() if isinstance(branch_name, str) else ""
        if not name:
            return {
                "ok": False,
                "error_code": "INVALID_BRANCH_NAME",
                "items": [],
                "message": "Provide a branch name or city.",
            }

        lookup_name = name.lower()
        city = lookup_name.removesuffix(" branch").strip()
        branch_query = branch_query.where(
            (func.lower(func.trim(Branch.name)) == lookup_name)
            | func.lower(func.trim(Branch.location)).in_([lookup_name, city])
        ).order_by(Branch.id)
        reference = {"branch_name": name}
        label = name
    else:
        try:
            parsed_branch_id = int(str(branch_id).strip())
            if parsed_branch_id <= 0:
                raise ValueError("branch_id must be positive")
        except (ValueError, TypeError):
            return {
                "ok": False,
                "error_code": "INVALID_BRANCH_ID",
                "branch_id": branch_id,
                "items": [],
                "message": "branch_id must be a valid positive integer.",
            }

        branch_query = branch_query.where(Branch.id == parsed_branch_id)
        reference = {"branch_id": parsed_branch_id}
        label = str(parsed_branch_id)

    with _get_session() as (session, err):
        if session is None:
            return {
                "ok": False,
                "error_code": err,
                **reference,
                "items": [],
                "message": "Unable to open ORM session for branch stock query.",
            }

        try:
            matches = session.execute(branch_query).all()
            if lookup_name is not None:
                named_matches = [
                    match for match in matches
                    if match.name.strip().lower() == lookup_name
                ]
                exact_names = [match for match in named_matches if match.name == name]
                matches = exact_names or named_matches or matches

            if not matches:
                return {
                    "ok": False,
                    "error_code": "BRANCH_NOT_FOUND",
                    **reference,
                    "items": [],
                    "message": f"Branch {label} was not found.",
                }
            if len(matches) > 1:
                return {
                    "ok": False,
                    "error_code": "AMBIGUOUS_BRANCH_NAME",
                    **reference,
                    "items": [],
                    "matches": [
                        {
                            "branch_id": row.id,
                            "branch_name": row.name,
                            "location": row.location,
                        }
                        for row in matches
                    ],
                    "message": "Multiple branches match. Choose a specific branch by name.",
                }

            resolved_id, resolved_name, location = matches[0]

            stmt = (
                select(Stock.product_id, Stock.quantity)
                .where(Stock.branch_id == resolved_id)
                .order_by(Stock.product_id.asc())
            )
            rows = session.execute(stmt).all()
        except Exception as exc:
            return {
                "ok": False,
                "error_code": f"ORM_QUERY_ERROR: {type(exc).__name__}",
                **reference,
                "items": [],
                "message": "Failed to query branch stock via ORM.",
            }

    items = [
        {
            "product_id": str(product_id),
            "quantity": int(quantity or 0),
        }
        for product_id, quantity in rows
    ]

    return {
        "ok": True,
        "branch_id": int(resolved_id),
        "branch_name": str(resolved_name),
        "location": str(location),
        "item_count": len(items),
        "items": items,
    }


def check_shopping_list(items: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(items, list) or len(items) == 0:
        return {
            "ok": False,
            "error_code": "EMPTY_SHOPPING_LIST",
            "fulfilling_branches": [],
            "partial_branches": [],
            "message": "Shopping list must contain at least one item.",
        }

    required: dict[str, int] = {}
    for entry in items:
        if not isinstance(entry, dict):
            return {
                "ok": False,
                "error_code": "INVALID_SHOPPING_ITEM",
                "fulfilling_branches": [],
                "partial_branches": [],
                "message": "Each item must be an object with product_id and quantity.",
            }
        pid = str(entry.get("product_id", "")).strip()
        qty = entry.get("quantity")
        if not pid or not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
            return {
                "ok": False,
                "error_code": "INVALID_SHOPPING_ITEM",
                "fulfilling_branches": [],
                "partial_branches": [],
                "message": "Each item requires a non-empty product_id and a positive integer quantity.",
            }
        required[pid] = required.get(pid, 0) + qty

    with _get_session() as (session, err):
        if session is None:
            return {
                "ok": False,
                "error_code": err,
                "fulfilling_branches": [],
                "partial_branches": [],
                "message": "Unable to open ORM session for shopping list check.",
            }

        try:
            branches_rows = session.execute(
                select(Branch.id, Branch.name, Branch.location).order_by(Branch.id.asc())
            ).all()

            stock_stmt = (
                select(Stock.branch_id, Stock.product_id, Stock.quantity)
                .where(Stock.product_id.in_(list(required.keys())))
                .order_by(Stock.branch_id.asc(), Stock.product_id.asc())
            )
            stock_rows = session.execute(stock_stmt).all()
        except Exception as exc:
            return {
                "ok": False,
                "error_code": f"ORM_QUERY_ERROR: {type(exc).__name__}",
                "fulfilling_branches": [],
                "partial_branches": [],
                "message": "Failed to evaluate shopping list via ORM.",
            }

    stock_by_branch: dict[int, dict[str, int]] = {}
    for branch_id, product_id, quantity in stock_rows:
        bid = int(branch_id)
        stock_by_branch.setdefault(bid, {})[str(product_id)] = int(quantity or 0)

    fulfilling_branches: list[dict[str, Any]] = []
    partial_branches: list[dict[str, Any]] = []

    for branch_id, branch_name, location in branches_rows:
        bid = int(branch_id)
        available_map = stock_by_branch.get(bid, {})
        covered_items: list[dict[str, Any]] = []
        shortages: list[dict[str, Any]] = []

        for pid, req_qty in required.items():
            avail_qty = available_map.get(pid, 0)
            if avail_qty >= req_qty:
                covered_items.append(
                    {
                        "product_id": pid,
                        "required_quantity": req_qty,
                        "available_quantity": avail_qty,
                    }
                )
            else:
                shortages.append(
                    {
                        "product_id": pid,
                        "required_quantity": req_qty,
                        "available_quantity": avail_qty,
                        "missing_quantity": req_qty - avail_qty,
                    }
                )

        if not shortages:
            fulfilling_branches.append(
                {
                    "branch_id": bid,
                    "branch_name": str(branch_name),
                    "location": str(location),
                    "items": covered_items,
                }
            )
        else:
            partial_branches.append(
                {
                    "branch_id": bid,
                    "branch_name": str(branch_name),
                    "location": str(location),
                    "fulfilled_items": covered_items,
                    "shortages": shortages,
                }
            )

    return {
        "ok": True,
        "required_items": [
            {"product_id": pid, "quantity": qty} for pid, qty in required.items()
        ],
        "fulfilling_branches": fulfilling_branches,
        "partial_branches": partial_branches,
    }
