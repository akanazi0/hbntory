"""Import supplier identifiers into existing deployed branch stock."""

import argparse
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database.models import Branch, Stock
from app.database.session import SessionLocal, engine


def load_stock_rows(
    catalog_path: Path, branch_ids: list[int], default_quantity: int | None
) -> list[dict[str, int | str]]:
    products = json.loads(catalog_path.read_text(encoding="utf-8-sig"))["products"]
    stock: dict[str, int] = {}
    for product in products:
        sku = product.get("sku")
        if not isinstance(sku, str) or not 1 <= len(sku.strip()) <= 64:
            raise ValueError("Every product must have a supplier SKU between 1 and 64 characters.")
        sku = sku.strip()
        if sku in stock:
            raise ValueError(f"Duplicate supplier SKU in the input: {sku}")
        quantity = product.get("quantity", default_quantity)
        if type(quantity) is not int or quantity < 0:
            raise ValueError(f"Provide a non-negative quantity for {sku} or set --quantity.")
        stock[sku] = quantity

    if not stock:
        raise ValueError("The catalog contains no products.")

    return [
        {"branch_id": branch_id, "product_id": sku, "quantity": quantity}
        for branch_id in sorted(set(branch_ids))
        for sku, quantity in stock.items()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path, help="Path to the private supplier JSON file")
    parser.add_argument("--branch-id", type=int, action="append", required=True)
    parser.add_argument("--quantity", type=int, help="Quantity for products with no quantity in the input")
    args = parser.parse_args()

    if engine.dialect.name != "postgresql" or not engine.url.host:
        parser.error("DATABASE_URL must point to the deployed PostgreSQL database.")
    if any(branch_id <= 0 for branch_id in args.branch_id):
        parser.error("Each --branch-id must be a positive integer.")
    try:
        rows = load_stock_rows(args.catalog, args.branch_id, args.quantity)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))

    with SessionLocal.begin() as session:
        branch_ids = set(args.branch_id)
        existing = set(session.scalars(select(Branch.id).where(Branch.id.in_(branch_ids))))
        if missing := branch_ids - existing:
            parser.error(f"Branch IDs not found: {', '.join(map(str, sorted(missing)))}")

        statement = insert(Stock).values(rows).on_conflict_do_nothing(
            index_elements=[Stock.branch_id, Stock.product_id]
        ).returning(Stock.id)
        inserted = len(session.scalars(statement).all())

    print(f"Inserted {inserted} stock rows. Existing quantities were preserved.")


if __name__ == "__main__":
    main()
