from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.auth_dependencies import get_current_user, require_user
from app.database.models import User
from app.database.session import get_db
from app.stock.dto.create_stock_dto import CreateStockDto
from app.stock.dto.read_stock_dto import ReadStockDto
from app.stock.dto.update_stock_dto import UpdateStockDto
from app.stock.stock_service import StockService

router = APIRouter(
    prefix="/stock", tags=["stock"], dependencies=[Depends(require_user)]
)


def get_service(db: Session = Depends(get_db)) -> StockService:
    """Create a StockService."""
    return StockService(db)


@router.post("", response_model=ReadStockDto, status_code=201)
def create_stock(
    data: CreateStockDto,
    current_user: User = Depends(get_current_user),
    service=Depends(get_service),
):
    """Add a product to the user's branch."""
    return service.create_stock(data, current_user)


@router.patch("/{stock_id}", response_model=ReadStockDto)
def update_stock(
    stock_id: int,
    data: UpdateStockDto,
    current_user: User = Depends(get_current_user),
    service=Depends(get_service),
):
    """Add to or remove from a stock quantity."""
    return service.update_stock(stock_id, data, current_user)


@router.delete("/{stock_id}", response_model=ReadStockDto)
def delete_stock(
    stock_id: int,
    current_user: User = Depends(get_current_user),
    service=Depends(get_service),
):
    """Delete a stock row."""
    return service.delete_stock(stock_id, current_user)


@router.get("", response_model=list[ReadStockDto])
def get_stock(
    branch_id: int | None = None,
    current_user: User = Depends(get_current_user),
    service=Depends(get_service),
):
    """List stock. Users see only their own branch."""
    return service.get_stock(branch_id, current_user)
