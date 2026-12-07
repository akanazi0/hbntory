from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.stock.dto.create_stock_dto import CreateStockDto
from app.stock.dto.read_stock_dto import ReadStockDto
from app.stock.dto.update_stock_dto import UpdateStockDto
from app.stock.stock_service import StockService
from app.auth.auth_dependencies import require_user

router = APIRouter(prefix="/stock", tags=["stock"])


def get_service(db: Session = Depends(get_db)) -> StockService:
    """Create a StockService."""
    return StockService(db)


@router.post(
    "",
    response_model=ReadStockDto,
    status_code=201,
    dependencies=[Depends(require_user)],
)
def create_stock(data: CreateStockDto, service=Depends(get_service)):
    """Add a product to a branch."""
    return service.create_stock(data)


@router.patch(
    "/{stock_id}", response_model=ReadStockDto, dependencies=[Depends(require_user)]
)
def update_stock(stock_id: int, data: UpdateStockDto, service=Depends(get_service)):
    """Add to or remove from a stock quantity."""
    return service.update_stock(stock_id, data)


@router.delete(
    "/{stock_id}", response_model=ReadStockDto, dependencies=[Depends(require_user)]
)
def delete_stock(stock_id: int, service=Depends(get_service)):
    """Delete a stock row."""
    return service.delete_stock(stock_id)


@router.get("", response_model=list[ReadStockDto])
def get_stock(branch_id: int | None = None, service=Depends(get_service)):
    """List stock, optionally for one branch."""
    return service.get_stock(branch_id)
