"""Business logic for stock."""

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database.models import Branch, Stock
from app.stock.dto.create_stock_dto import CreateStockDto
from app.stock.dto.update_stock_dto import UpdateStockDto


class StockService:
    """Business logic for stock."""

    def __init__(self, db: Session):
        """Store the session for all methods."""
        self.db = db

    def create_stock(self, data: CreateStockDto) -> Stock:
        """Add a product to a branch."""

        if not self.db.get(Branch, data.branch_id):
            raise HTTPException(404, "Branch not found")
        exists = select(Stock).filter_by(
            branch_id=data.branch_id, product_id=data.product_id
        )
        if self.db.scalar(exists):
            raise HTTPException(409, "Product already in this branch")

        stock = Stock(**data.model_dump())
        self.db.add(stock)
        self.db.commit()
        return stock

    def delete_stock(self, stock_id: int) -> Stock:
        """Delete a stock row and return it."""
        stock = self.db.get(Stock, stock_id)
        if not stock:
            raise HTTPException(404, "Stock not found")
        self.db.delete(stock)
        self.db.commit()
        return stock

    def get_stock(self, branch_id: int | None = None) -> list[Stock]:
        """Return all stock, or only one branch's stock."""
        query = select(Stock)
        if branch_id is not None:
            query = query.filter_by(branch_id=branch_id)
        return list(self.db.scalars(query))

    def update_stock(self, stock_id: int, data: UpdateStockDto) -> Stock:
        """Add to or remove from a stock quantity."""
        stock = self.db.scalar(
            update(Stock)
            .where(Stock.id == stock_id, Stock.quantity + data.change >= 0)
            .values(quantity=Stock.quantity + data.change)
            .returning(Stock)
        )
        if stock is None:
            self.db.rollback()
            if self.db.get(Stock, stock_id) is None:
                raise HTTPException(404, "Stock not found")
            raise HTTPException(400, "Not enough stock")
        self.db.commit()
        return stock
