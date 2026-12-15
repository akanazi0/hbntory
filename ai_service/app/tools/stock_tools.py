from typing import Any

from sqlalchemy import func, select

from hbntory.ai_service.app.tools.db import Branch, Stock, get_session, require_deployed_stock_database

__all__ = [
    "check_shopping_list",
    "get_branch_stock",
    "get_product_stock_across_branches",
    "list_branches",
    "require_deployed_stock_database",
]


def list_branches() -> dict[str, Any]:
    with get_session() as (session, err):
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

    with get_session() as (session, err):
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

    with get_session() as (session, err):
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

    with get_session() as (session, err):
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