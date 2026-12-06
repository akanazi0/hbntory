"""DTO for changing a stock quantity."""

from pydantic import BaseModel


class UpdateStockDto(BaseModel):
    """Amount to add (positive) or remove (negative)."""

    change: int
