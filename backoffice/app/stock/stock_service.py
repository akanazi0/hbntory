from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database.models import Branch, Stock, User, UserRole
from app.stock.external_api import get_products, product_exists
from app.stock.dto.create_stock_dto import CreateStockDto
from app.stock.dto.update_stock_dto import UpdateStockDto


class StockService:
    """Business logic for stock."""

    def __init__(self, db: Session):
        """Store the session for all methods."""
        self.db = db

    def create_stock(self, data: CreateStockDto, current_user: User) -> Stock:
        """Add a product to the user's branch."""
        if data.branch_id != current_user.branch_id:
            raise HTTPException(404, "Branch not found")
        if not self.db.get(Branch, data.branch_id):
            raise HTTPException(404, "Branch not found")
        exists = select(Stock).filter_by(
            branch_id=data.branch_id, product_id=data.product_id
        )
        if self.db.scalar(exists):
            raise HTTPException(409, "Product already in this branch")
        if not product_exists(data.product_id):
            raise HTTPException(422, "Product does not exist")

        stock = Stock(**data.model_dump())
        self.db.add(stock)
        self.db.commit()
        return stock

    def delete_stock(self, stock_id: int, current_user: User) -> Stock:
        """Delete a stock row from the user's branch and return it."""
        stock = self.db.get(Stock, stock_id)
        if not stock or stock.branch_id != current_user.branch_id:
            raise HTTPException(404, "Stock not found")
        self.db.delete(stock)
        self.db.commit()
        return stock

    def get_stock(self, branch_id: int | None, current_user: User) -> list[Stock]:
        """Return stock. Users see only their own branch."""
        if current_user.role == UserRole.user:
            branch_id = current_user.branch_id

        query = select(Stock)
        if branch_id is not None:
            query = query.filter_by(branch_id=branch_id)
        stocks = list(self.db.scalars(query))

        try:
            products = {product["sku"]: product for product in get_products()}
        except HTTPException:
            products = {}
        for stock in stocks:
            stock.product = products.get(stock.product_id)
        return stocks

    def update_stock(
        self, stock_id: int, data: UpdateStockDto, current_user: User
    ) -> Stock:
        """Add to or remove from a stock quantity in the user's branch."""
        if data.change == 0:
            raise HTTPException(422, "Change must not be zero")
        stock = self.db.scalar(
            update(Stock)
            .where(
                Stock.id == stock_id,
                Stock.branch_id == current_user.branch_id,
                Stock.quantity + data.change >= 0,
            )
            .values(quantity=Stock.quantity + data.change)
            .returning(Stock)
        )
        if stock is None:
            self.db.rollback()
            existing = self.db.get(Stock, stock_id)
            if existing is None or existing.branch_id != current_user.branch_id:
                raise HTTPException(404, "Stock not found")
            raise HTTPException(400, "Not enough stock")
        self.db.commit()
        return stock
