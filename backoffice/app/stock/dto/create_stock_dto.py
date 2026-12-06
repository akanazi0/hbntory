"""DTO for creating a stock row."""

from pydantic import BaseModel, Field


class CreateStockDto(BaseModel):
    """Data needed to add a product to a branch."""

    branch_id: int
    product_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(default=0, ge=0)
