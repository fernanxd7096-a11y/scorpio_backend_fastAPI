"""Endpoints de análisis inteligente de datos (upload de archivos + consultas naturales)."""

import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.conversation import UploadedDataset
from app.schemas.chat import (
    ColumnInfo,
    DatasetAnalysis,
    NaturalQueryRequest,
    NaturalQueryResponse,
)
from app.services import dataset_analyzer

router = APIRouter()

# Cache en memoria de DataFrames cargados (por dataset_id)
_df_cache: dict[int, "pd.DataFrame"] = {}


@router.post("/datasets/upload", response_model=DatasetAnalysis)
async def upload_dataset(
    file: UploadFile = File(...), db: Session = Depends(get_db)
) -> DatasetAnalysis:
    """Sube un CSV, Excel, JSON o SQL. SCORPIO lo analiza automáticamente:
    - Perfila cada columna (tipo, nulos, outliers)
    - Detecta anomalías (duplicados, valores atípicos)
    - Genera insights y sugiere consultas útiles
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Nombre de archivo requerido")

    content = await file.read()
    if len(content) > 50 * 1024 * 1024:  # 50 MB máx
        raise HTTPException(status_code=413, detail="Archivo demasiado grande (máx 50MB)")

    try:
        df, file_type = dataset_analyzer.load_dataframe(content, file.filename)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"Error al procesar '{file.filename}': {e}")

    # Perfilar columnas
    columns = dataset_analyzer.profile_columns(df)
    anomalies = dataset_analyzer.detect_anomalies(df)
    insights = dataset_analyzer.generate_insights(df, columns)
    suggested = dataset_analyzer.suggest_queries(df, columns)

    # Generar muestra
    sample = dataset_analyzer._df_to_dicts(df, max_rows=5)

    # Generar resumen textual
    summary_parts = [
        f"Dataset '{file.filename}': {len(df)} filas × {len(df.columns)} columnas.",
    ]
    if anomalies:
        summary_parts.append(f"Se detectaron {len(anomalies)} anomalías.")
    summary = " ".join(summary_parts)

    # Guardar en BD
    ds = UploadedDataset(
        filename=file.filename,
        file_type=file_type,
        row_count=len(df),
        column_count=len(df.columns),
        columns_json=json.dumps([c.model_dump() for c in columns], ensure_ascii=False),
        summary=summary,
        sample_data_json=json.dumps(sample, ensure_ascii=False, default=str),
        analysis_json=json.dumps(
            {
                "insights": insights,
                "anomalies": anomalies,
                "suggested_queries": suggested,
            },
            ensure_ascii=False,
        ),
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)

    # Cachear DataFrame para consultas
    _df_cache[ds.id] = df

    return DatasetAnalysis(
        id=ds.id,
        filename=ds.filename,
        file_type=ds.file_type,
        row_count=ds.row_count,
        column_count=ds.column_count,
        columns=columns,
        summary=summary,
        insights=insights,
        suggested_queries=suggested,
        anomalies=anomalies,
    )


@router.get("/datasets", response_model=list[DatasetAnalysis])
def list_datasets(limit: int = 20, db: Session = Depends(get_db)) -> list[DatasetAnalysis]:
    """Lista los datasets subidos con su análisis."""
    rows = (
        db.query(UploadedDataset)
        .order_by(UploadedDataset.id.desc())
        .limit(limit)
        .all()
    )
    out: list[DatasetAnalysis] = []
    for ds in rows:
        try:
            columns = [ColumnInfo(**c) for c in json.loads(ds.columns_json)]
        except Exception:
            columns = []
        try:
            analysis = json.loads(ds.analysis_json)
        except Exception:
            analysis = {}

        out.append(
            DatasetAnalysis(
                id=ds.id,
                filename=ds.filename,
                file_type=ds.file_type,
                row_count=ds.row_count,
                column_count=ds.column_count,
                columns=columns,
                summary=ds.summary,
                insights=analysis.get("insights", []),
                suggested_queries=analysis.get("suggested_queries", []),
                anomalies=analysis.get("anomalies", []),
            )
        )
    return out


@router.get("/datasets/{dataset_id}", response_model=DatasetAnalysis)
def get_dataset(dataset_id: int, db: Session = Depends(get_db)) -> DatasetAnalysis:
    """Obtiene el análisis de un dataset específico."""
    ds = db.get(UploadedDataset, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset no encontrado")

    try:
        columns = [ColumnInfo(**c) for c in json.loads(ds.columns_json)]
    except Exception:
        columns = []
    try:
        analysis = json.loads(ds.analysis_json)
    except Exception:
        analysis = {}

    return DatasetAnalysis(
        id=ds.id,
        filename=ds.filename,
        file_type=ds.file_type,
        row_count=ds.row_count,
        column_count=ds.column_count,
        columns=columns,
        summary=ds.summary,
        insights=analysis.get("insights", []),
        suggested_queries=analysis.get("suggested_queries", []),
        anomalies=analysis.get("anomalies", []),
    )


@router.post("/datasets/query", response_model=NaturalQueryResponse)
def query_dataset(
    body: NaturalQueryRequest, db: Session = Depends(get_db)
) -> NaturalQueryResponse:
    """Haz una pregunta en español sobre un dataset subido.

    Ejemplos:
    - "¿Cuál es el promedio de ventas?"
    - "¿Hay duplicados?"
    - "Top 10 clientes por monto"
    - "Dame un resumen ejecutivo"
    """
    ds = db.get(UploadedDataset, body.dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset no encontrado")

    # Intentar obtener DataFrame del cache
    df = _df_cache.get(body.dataset_id)
    if df is None:
        # Reconstruir desde sample_data (limitado pero funcional)
        try:
            import pandas as pd

            sample = json.loads(ds.sample_data_json)
            if sample:
                df = pd.DataFrame(sample)
                _df_cache[body.dataset_id] = df
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Dataset no disponible en memoria. Vuelve a subirlo.",
                )
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Dataset no disponible en memoria. Vuelve a subirlo.",
            )

    result = dataset_analyzer.execute_natural_query(df, body.question)
    return NaturalQueryResponse(
        question=body.question,
        generated_query=result["generated_query"],
        result_summary=result["result_summary"],
        result_data=result["result_data"],
        explanation=result["explanation"],
    )
