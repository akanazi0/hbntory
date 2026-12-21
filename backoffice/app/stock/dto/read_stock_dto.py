"""DTO for returning stock data."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.stock.dto.create_stock_dto import CreateStockDto


class CatalogProductDto(BaseModel):
    sku: str
    name: str
    unit_price: float


class ReadProductDto(BaseModel):
    """Product details from the external Product API."""

    name: str
    unit_price: float
    description: str | None = None
    category: str | None = None
    brand: str | None = None


class ReadStockDto(CreateStockDto):
    """Stock data sent in responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    quantity: int
    created_at: datetime
    product: ReadProductDto | None = None
