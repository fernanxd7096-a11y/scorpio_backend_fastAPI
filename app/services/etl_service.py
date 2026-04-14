import pandas as pd

from app.schemas.normalized import NormalizedSale


def normalize_sales(rows: list[NormalizedSale]) -> pd.DataFrame:
    return pd.DataFrame([r.model_dump() for r in rows])
