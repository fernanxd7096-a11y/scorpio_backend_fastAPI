from fastapi import APIRouter

from app.schemas.normalized import NormalizedSale
from app.services.etl_service import normalize_sales

router = APIRouter()


@router.post("/etl/test")
def etl_test(data: list[NormalizedSale]):
    df = normalize_sales(data)
    return {"rows": len(df), "columns": list(df.columns)}