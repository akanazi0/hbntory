"""DTO for returning stock data."""

from datetime import datetime

from pydantic import ConfigDict

from app.stock.dto.create_stock_dto import CreateStockDto


class ReadStockDto(CreateStockDto):
    """Stock data sent in responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
