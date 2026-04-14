"""Motor de análisis inteligente de datasets.

Cuando el usuario sube un archivo (CSV, Excel, JSON, SQL), SCORPIO:
1. Detecta la estructura automáticamente
2. Genera un perfil completo de cada columna
3. Identifica anomalías (outliers, nulos, duplicados)
4. Sugiere consultas útiles en lenguaje natural
5. Permite hacer preguntas sobre los datos en español
"""

from __future__ import annotations

import io
import json
import re
import statistics
from typing import Any

import pandas as pd

from app.schemas.chat import ColumnInfo


# ─── Carga de archivos ───────────────────────────────────────────────
def load_dataframe(content: bytes, filename: str) -> tuple[pd.DataFrame, str]:
    """Carga un archivo a DataFrame detectando formato automáticamente."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext in ("csv", "tsv", "txt"):
        for enc in ("utf-8", "latin-1", "cp1252"):
            try:
                sep = "\t" if ext == "tsv" else None  # auto-detect
                df = pd.read_csv(io.BytesIO(content), encoding=enc, sep=sep, engine="python")
                if len(df.columns) == 1 and ";" in df.columns[0]:
                    df = pd.read_csv(io.BytesIO(content), encoding=enc, sep=";")
                return df, "csv"
            except Exception:
                continue
        raise ValueError(f"No se pudo leer '{filename}' con ninguna codificación.")
    elif ext in ("xlsx", "xls"):
        df = pd.read_excel(io.BytesIO(content))
        return df, "xlsx"
    elif ext == "json":
        data = json.loads(content.decode("utf-8"))
        if isinstance(data, list):
            df = pd.DataFrame(data)
        elif isinstance(data, dict):
            if any(isinstance(v, list) for v in data.values()):
                # JSON con listas como columnas
                df = pd.DataFrame(data)
            else:
                df = pd.DataFrame([data])
        else:
            raise ValueError("Formato JSON no soportado")
        return df, "json"
    elif ext == "sql":
        df = _parse_sql_to_dataframe(content, filename)
        return df, "sql"
    else:
        raise ValueError(f"Formato '{ext}' no soportado. Usa CSV, Excel, JSON o SQL.")


# ─── Perfil de columnas ──────────────────────────────────────────────
def profile_columns(df: pd.DataFrame) -> list[ColumnInfo]:
    """Genera perfil detallado de cada columna."""
    profiles: list[ColumnInfo] = []
    for col in df.columns:
        series = df[col]
        dtype_str = str(series.dtype)
        null_count = int(series.isnull().sum())
        unique_count = int(series.nunique())

        # Muestras de valores
        non_null = series.dropna()
        samples = [str(v) for v in non_null.head(5).tolist()]

        min_val = max_val = mean_val = None
        if pd.api.types.is_numeric_dtype(series):
            dtype_str = "numérico"
            if len(non_null) > 0:
                min_val = str(non_null.min())
                max_val = str(non_null.max())
                mean_val = f"{non_null.mean():.2f}"
        elif pd.api.types.is_datetime64_any_dtype(series):
            dtype_str = "fecha"
            if len(non_null) > 0:
                min_val = str(non_null.min())
                max_val = str(non_null.max())
        elif pd.api.types.is_string_dtype(series) or series.dtype == object:
            dtype_str = "texto"
            # Intentar detectar fechas ocultas
            if unique_count > 1:
                sample_vals = non_null.head(20).astype(str).tolist()
                date_pattern = re.compile(r"\d{2,4}[-/]\d{1,2}[-/]\d{1,4}")
                date_matches = sum(1 for v in sample_vals if date_pattern.search(v))
                if date_matches > len(sample_vals) * 0.6:
                    dtype_str = "fecha (detectada)"

        profiles.append(
            ColumnInfo(
                name=str(col),
                dtype=dtype_str,
                null_count=null_count,
                unique_count=unique_count,
                sample_values=samples,
                min_val=min_val,
                max_val=max_val,
                mean_val=mean_val,
            )
        )
    return profiles


# ─── Detección de anomalías ──────────────────────────────────────────
def detect_anomalies(df: pd.DataFrame) -> list[str]:
    """Detecta problemas comunes en los datos."""
    anomalies: list[str] = []

    total = len(df)
    if total == 0:
        anomalies.append("⚠️ El dataset está vacío.")
        return anomalies

    # Duplicados
    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        pct = (dup_count / total) * 100
        anomalies.append(f"🔁 {dup_count} filas duplicadas ({pct:.1f}% del total)")

    # Nulos por columna
    for col in df.columns:
        null_pct = (df[col].isnull().sum() / total) * 100
        if null_pct > 50:
            anomalies.append(f"🕳️ Columna '{col}' tiene {null_pct:.0f}% valores nulos")
        elif null_pct > 20:
            anomalies.append(f"⚠️ Columna '{col}' tiene {null_pct:.0f}% valores nulos")

    # Outliers en columnas numéricas (IQR)
    for col in df.select_dtypes(include=["number"]).columns:
        series = df[col].dropna()
        if len(series) < 10:
            continue
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        outliers = series[(series < lower) | (series > upper)]
        if len(outliers) > 0:
            anomalies.append(
                f"📊 Columna '{col}': {len(outliers)} valores atípicos "
                f"(fuera de [{lower:.2f}, {upper:.2f}])"
            )

    # Columnas con un solo valor
    for col in df.columns:
        if df[col].nunique() == 1:
            anomalies.append(f"📌 Columna '{col}' tiene un solo valor único (¿es necesaria?)")

    return anomalies


# ─── Generación de insights ──────────────────────────────────────────
def generate_insights(df: pd.DataFrame, profiles: list[ColumnInfo]) -> list[str]:
    """Genera observaciones inteligentes sobre el dataset."""
    insights: list[str] = []

    total = len(df)
    n_cols = len(df.columns)
    insights.append(f"📋 Dataset con {total:,} filas y {n_cols} columnas")

    # Tipos de datos
    numeric_cols = [p for p in profiles if p.dtype == "numérico"]
    text_cols = [p for p in profiles if p.dtype == "texto"]
    date_cols = [p for p in profiles if "fecha" in p.dtype]

    if numeric_cols:
        insights.append(f"🔢 {len(numeric_cols)} columnas numéricas: {', '.join(c.name for c in numeric_cols[:5])}")
    if text_cols:
        insights.append(f"📝 {len(text_cols)} columnas de texto: {', '.join(c.name for c in text_cols[:5])}")
    if date_cols:
        insights.append(f"📅 {len(date_cols)} columnas de fecha: {', '.join(c.name for c in date_cols[:5])}")

    # Correlaciones fuertes entre numéricas
    if len(numeric_cols) >= 2:
        try:
            num_df = df[[p.name for p in numeric_cols]].dropna()
            if len(num_df) > 5:
                corr = num_df.corr()
                for i, col1 in enumerate(corr.columns):
                    for col2 in corr.columns[i + 1 :]:
                        val = abs(corr.loc[col1, col2])
                        if val > 0.8:
                            insights.append(
                                f"🔗 Correlación fuerte ({val:.2f}) entre '{col1}' y '{col2}'"
                            )
        except Exception:
            pass

    # Distribución de categorías
    for p in text_cols[:3]:
        if 2 <= p.unique_count <= 20:
            col_data = df[p.name].value_counts().head(5)
            top = ", ".join(f"{k} ({v})" for k, v in col_data.items())
            insights.append(f"📊 Distribución de '{p.name}': {top}")

    return insights


# ─── Sugerencias de consultas ────────────────────────────────────────
def suggest_queries(df: pd.DataFrame, profiles: list[ColumnInfo]) -> list[str]:
    """Sugiere preguntas que el usuario podría hacer sobre los datos."""
    queries: list[str] = []

    numeric_cols = [p for p in profiles if p.dtype == "numérico"]
    text_cols = [p for p in profiles if p.dtype == "texto"]
    date_cols = [p for p in profiles if "fecha" in p.dtype]

    if numeric_cols:
        col = numeric_cols[0].name
        queries.append(f"¿Cuál es el promedio de '{col}'?")
        queries.append(f"¿Cuáles son los top 10 valores más altos de '{col}'?")
        if len(numeric_cols) >= 2:
            col2 = numeric_cols[1].name
            queries.append(f"¿Existe correlación entre '{col}' y '{col2}'?")

    if text_cols:
        col = text_cols[0].name
        queries.append(f"¿Cuántos registros hay por cada '{col}'?")
        if numeric_cols:
            queries.append(f"¿Cuál es el promedio de '{numeric_cols[0].name}' agrupado por '{col}'?")

    if date_cols:
        queries.append(f"¿Cuál es la tendencia a lo largo del tiempo?")

    queries.append("¿Hay datos duplicados o inconsistentes?")
    queries.append("Dame un resumen ejecutivo de estos datos")

    return queries[:8]


# ─── Ejecutar consulta en lenguaje natural ───────────────────────────
def execute_natural_query(df: pd.DataFrame, question: str) -> dict[str, Any]:
    """Interpreta una pregunta en español y ejecuta sobre el DataFrame.

    Funciona sin LLM externo usando heurísticas de NLP básico.
    Si hay LLM configurado, genera código pandas dinámico.
    """
    q = question.lower().strip()
    result: dict[str, Any] = {
        "generated_query": "",
        "result_summary": "",
        "result_data": [],
        "explanation": "",
    }

    try:
        # ── Resumen general ──
        if any(w in q for w in ["resumen", "resume", "describe", "descripcion", "general"]):
            desc = df.describe(include="all").round(2)
            result["generated_query"] = "df.describe(include='all')"
            result["result_data"] = _df_to_dicts(desc.reset_index(), max_rows=30)
            result["result_summary"] = f"Resumen estadístico de {len(df)} filas y {len(df.columns)} columnas."
            result["explanation"] = "Se generó un resumen estadístico completo del dataset."
            return result

        # ── Duplicados ──
        if "duplicad" in q:
            dups = df[df.duplicated(keep=False)]
            result["generated_query"] = "df[df.duplicated(keep=False)]"
            result["result_data"] = _df_to_dicts(dups, max_rows=20)
            result["result_summary"] = f"Se encontraron {len(dups)} filas duplicadas."
            result["explanation"] = "Filas que aparecen más de una vez en el dataset."
            return result

        # ── Nulos ──
        if "nul" in q or "faltante" in q or "vac" in q:
            null_info = df.isnull().sum().reset_index()
            null_info.columns = ["columna", "nulos"]
            null_info = null_info[null_info["nulos"] > 0]
            result["generated_query"] = "df.isnull().sum()"
            result["result_data"] = _df_to_dicts(null_info)
            result["result_summary"] = f"{len(null_info)} columnas con valores nulos."
            result["explanation"] = "Conteo de valores faltantes por columna."
            return result

        # ── Promedio / media ──
        col = _find_column(df, q)
        if any(w in q for w in ["promedio", "media", "mean", "average"]):
            if col and pd.api.types.is_numeric_dtype(df[col]):
                val = df[col].mean()
                result["generated_query"] = f"df['{col}'].mean()"
                result["result_summary"] = f"El promedio de '{col}' es {val:.2f}"
                result["result_data"] = [{"columna": col, "promedio": round(val, 2)}]
                result["explanation"] = f"Se calculó la media aritmética de la columna '{col}'."
                return result

        # ── Top / máximos ──
        if any(w in q for w in ["top", "mayor", "maximo", "alto", "ranking"]):
            n = _extract_number(q) or 10
            if col and pd.api.types.is_numeric_dtype(df[col]):
                top = df.nlargest(n, col)
                result["generated_query"] = f"df.nlargest({n}, '{col}')"
                result["result_data"] = _df_to_dicts(top, max_rows=n)
                result["result_summary"] = f"Top {n} valores más altos de '{col}'."
                result["explanation"] = f"Se ordenó el dataset por '{col}' descendente y se tomaron los primeros {n}."
                return result

        # ── Mínimos ──
        if any(w in q for w in ["menor", "minimo", "bajo", "bottom"]):
            n = _extract_number(q) or 10
            if col and pd.api.types.is_numeric_dtype(df[col]):
                bottom = df.nsmallest(n, col)
                result["generated_query"] = f"df.nsmallest({n}, '{col}')"
                result["result_data"] = _df_to_dicts(bottom, max_rows=n)
                result["result_summary"] = f"Top {n} valores más bajos de '{col}'."
                result["explanation"] = f"Se ordenó por '{col}' ascendente."
                return result

        # ── Conteo / agrupación ──
        if any(w in q for w in ["cuantos", "contar", "conteo", "agrupar", "grupo", "count"]):
            group_col = _find_text_column(df, q)
            if group_col:
                counts = df[group_col].value_counts().reset_index()
                counts.columns = [group_col, "conteo"]
                result["generated_query"] = f"df['{group_col}'].value_counts()"
                result["result_data"] = _df_to_dicts(counts, max_rows=20)
                result["result_summary"] = f"Conteo por '{group_col}': {len(counts)} categorías."
                result["explanation"] = f"Se agrupó por '{group_col}' y se contó la frecuencia."
                return result

        # ── Correlación ──
        if "correlacion" in q or "correlación" in q or "relacion" in q:
            numeric = df.select_dtypes(include=["number"])
            if len(numeric.columns) >= 2:
                corr = numeric.corr().round(3)
                result["generated_query"] = "df.select_dtypes(include=['number']).corr()"
                result["result_data"] = _df_to_dicts(corr.reset_index(), max_rows=20)
                result["result_summary"] = "Matriz de correlación entre variables numéricas."
                result["explanation"] = "Valores cercanos a 1 o -1 indican relación fuerte."
                return result

        # ── Tendencia (si hay fechas) ──
        if "tendencia" in q or "evolucion" in q or "tiempo" in q:
            date_col = _find_date_column(df)
            if date_col and col:
                df_sorted = df.sort_values(date_col)
                result["generated_query"] = f"df.sort_values('{date_col}')[['{date_col}', '{col}']]"
                result["result_data"] = _df_to_dicts(df_sorted[[date_col, col]], max_rows=30)
                result["result_summary"] = f"Evolución de '{col}' a lo largo de '{date_col}'."
                result["explanation"] = "Datos ordenados cronológicamente para ver tendencia."
                return result

        # ── Filtro genérico ──
        for c in df.columns:
            c_lower = c.lower()
            if c_lower in q:
                # Buscar un valor después del nombre de columna
                after = q.split(c_lower)[-1].strip()
                # Intentar buscar un valor
                for val in df[c].dropna().unique()[:100]:
                    if str(val).lower() in q:
                        filtered = df[df[c] == val]
                        result["generated_query"] = f"df[df['{c}'] == '{val}']"
                        result["result_data"] = _df_to_dicts(filtered, max_rows=20)
                        result["result_summary"] = f"{len(filtered)} filas donde '{c}' = '{val}'."
                        result["explanation"] = f"Se filtró el dataset por {c} = {val}."
                        return result

        # ── Fallback: resumen general ──
        desc = df.describe(include="all").round(2).head(8)
        result["generated_query"] = "df.describe(include='all')"
        result["result_data"] = _df_to_dicts(desc.reset_index(), max_rows=15)
        result["result_summary"] = (
            f"No encontré una operación exacta para tu pregunta. "
            f"Aquí tienes un resumen del dataset ({len(df)} filas, {len(df.columns)} columnas). "
            f"Intenta preguntar con nombres de columnas específicos: {', '.join(df.columns[:8])}"
        )
        result["explanation"] = (
            "La pregunta no coincidió con patrones conocidos. "
            "Prueba con: promedio de X, top 10 de X, cuántos por X, duplicados, nulos, correlación."
        )
        return result

    except Exception as e:
        result["result_summary"] = f"Error al procesar la consulta: {e}"
        result["explanation"] = "Ocurrió un error. Intenta reformular la pregunta."
        return result


# ─── Parser SQL ───────────────────────────────────────────────────────
def _parse_sql_to_dataframe(content: bytes, filename: str) -> pd.DataFrame:
    """Extrae datos de un archivo .sql (INSERT INTO) y los convierte a DataFrame.

    Soporta:
    - INSERT INTO tabla (col1, col2, ...) VALUES (v1, v2, ...), ...;
    - INSERT INTO tabla VALUES (v1, v2, ...);  (usa CREATE TABLE para nombres)
    - Múltiples sentencias INSERT (incluso a diferentes tablas)
    - Funciones SQL en valores: NOW(), CONCAT(...), UUID(), etc.
    - Comentarios SQL (-- y /* */)
    """
    # Decodificar contenido
    sql_text = None
    for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            sql_text = content.decode(enc)
            break
        except Exception:
            continue
    if sql_text is None:
        raise ValueError(f"No se pudo decodificar '{filename}'.")

    # Limpiar comentarios SQL
    sql_text = _strip_sql_comments(sql_text)

    # ── Extraer nombres de columnas de CREATE TABLE (fallback) ──
    create_columns: dict[str, list[str]] = {}  # tabla -> columnas
    for ct_match in re.finditer(
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"']?(\w+)[`\"']?\s*\(",
        sql_text,
        re.IGNORECASE,
    ):
        table_name = ct_match.group(1).lower()
        start = ct_match.end()
        # Encontrar el cuerpo del CREATE TABLE respetando paréntesis
        body = _extract_paren_body(sql_text, start - 1)
        if body:
            cols = []
            for line in body.split("\n"):
                line = line.strip().rstrip(",")
                if not line:
                    continue
                if re.match(
                    r"(?:PRIMARY|UNIQUE|INDEX|KEY|CONSTRAINT|FOREIGN|CHECK|PARTITION)",
                    line,
                    re.IGNORECASE,
                ):
                    continue
                col_match = re.match(r"[`\"']?(\w+)[`\"']?\s+", line)
                if col_match:
                    cols.append(col_match.group(1))
            if cols:
                create_columns[table_name] = cols

    # ── Extraer INSERT INTO ──
    insert_pattern = re.compile(
        r"INSERT\s+(?:IGNORE\s+)?INTO\s+[`\"']?(\w+)[`\"']?"  # grupo 1: nombre tabla
        r"\s*(?:\(([^)]*)\))?"  # grupo 2: lista de columnas (opcional, sin paréntesis anidados)
        r"\s*VALUES\s*",
        re.IGNORECASE,
    )

    # Agrupar por tabla: tabla -> {columns, rows}
    tables_data: dict[str, dict] = {}

    for match in insert_pattern.finditer(sql_text):
        table_name = match.group(1).lower()
        col_group = match.group(2)

        if table_name not in tables_data:
            tables_data[table_name] = {"columns": None, "rows": []}

        # Columnas del INSERT
        if col_group and tables_data[table_name]["columns"] is None:
            tables_data[table_name]["columns"] = [
                c.strip().strip("`\"'") for c in col_group.split(",")
            ]

        # Parsear los VALUES con parser robusto (maneja paréntesis anidados)
        values_start = match.end()
        tuples = _extract_value_tuples(sql_text, values_start)
        for raw_tuple in tuples:
            row = _split_sql_values(raw_tuple)
            tables_data[table_name]["rows"].append(row)

    if not tables_data:
        raise ValueError(
            f"No se encontraron sentencias INSERT INTO en '{filename}'. "
            "Asegúrate de que el archivo .sql contenga datos (INSERT INTO ... VALUES ...)."
        )

    # Elegir la tabla con más datos
    best_table = max(tables_data, key=lambda t: len(tables_data[t]["rows"]))
    data = tables_data[best_table]
    all_rows = data["rows"]
    columns = data["columns"]

    if not all_rows:
        raise ValueError(
            f"No se encontraron filas de datos en '{filename}'."
        )

    # Determinar nombres de columnas
    if columns is None:
        if best_table in create_columns:
            columns = create_columns[best_table]
        else:
            n_cols = len(all_rows[0]) if all_rows else 0
            columns = [f"col_{i+1}" for i in range(n_cols)]

    # Normalizar filas
    n_cols = len(columns)
    normalized: list[list[str | None]] = []
    for row in all_rows:
        if len(row) < n_cols:
            row.extend([None] * (n_cols - len(row)))
        elif len(row) > n_cols:
            row = row[:n_cols]
        normalized.append(row)

    df = pd.DataFrame(normalized, columns=columns)

    # Convertir tipos automáticamente
    for col in df.columns:
        converted = pd.to_numeric(df[col], errors="coerce")
        # Solo aplicar si al menos la mitad de los valores son numéricos
        non_null = converted.notna().sum()
        if non_null > len(df) * 0.5:
            df[col] = converted

    # Info en consola
    other_tables = [t for t in tables_data if t != best_table]
    if other_tables:
        print(
            f"[SQL Parser] Se encontraron {len(tables_data)} tablas. "
            f"Usando '{best_table}' ({len(all_rows)} filas). "
            f"Otras: {', '.join(other_tables)}"
        )

    return df


def _strip_sql_comments(sql: str) -> str:
    """Elimina comentarios SQL (-- y /* */) preservando strings."""
    result = []
    i = 0
    n = len(sql)
    while i < n:
        # Strings
        if sql[i] in ("'", '"'):
            quote = sql[i]
            result.append(sql[i])
            i += 1
            while i < n:
                if sql[i] == "\\" and i + 1 < n:
                    result.append(sql[i:i+2])
                    i += 2
                    continue
                result.append(sql[i])
                if sql[i] == quote:
                    i += 1
                    break
                i += 1
        # Block comment /* ... */
        elif sql[i] == "/" and i + 1 < n and sql[i+1] == "*":
            # Skip to */
            end = sql.find("*/", i + 2)
            if end == -1:
                break
            i = end + 2
            result.append(" ")
        # Line comment --
        elif sql[i] == "-" and i + 1 < n and sql[i+1] == "-":
            end = sql.find("\n", i)
            if end == -1:
                break
            i = end
        else:
            result.append(sql[i])
            i += 1
    return "".join(result)


def _extract_paren_body(sql: str, start: int) -> str | None:
    """Extrae el contenido entre paréntesis balanceados comenzando desde start."""
    if start >= len(sql) or sql[start] != "(":
        # Buscar el próximo (
        idx = sql.find("(", start)
        if idx == -1:
            return None
        start = idx

    depth = 0
    body_start = start + 1
    i = start
    while i < len(sql):
        ch = sql[i]
        if ch in ("'", '"'):
            i += 1
            while i < len(sql):
                if sql[i] == "\\" and i + 1 < len(sql):
                    i += 2
                    continue
                if sql[i] == ch:
                    break
                i += 1
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return sql[body_start:i]
        i += 1
    return None


def _extract_value_tuples(sql: str, start: int) -> list[str]:
    """Extrae todas las tuplas de VALUES respetando paréntesis anidados y strings.

    A partir de la posición 'start' (justo después de 'VALUES'),
    extrae el contenido de cada (...) hasta encontrar ';' o el fin.
    """
    tuples = []
    i = start
    n = len(sql)

    while i < n:
        ch = sql[i]
        # Saltar espacios
        if ch in (" ", "\t", "\n", "\r", ","):
            i += 1
            continue
        # Fin de la sentencia INSERT
        if ch == ";":
            break
        # Inicio de una tupla
        if ch == "(":
            depth = 1
            body_start = i + 1
            i += 1
            while i < n and depth > 0:
                c = sql[i]
                if c in ("'", '"'):
                    quote = c
                    i += 1
                    while i < n:
                        if sql[i] == "\\" and i + 1 < n:
                            i += 2
                            continue
                        if sql[i] == quote:
                            # Check for double-quote escape
                            if i + 1 < n and sql[i+1] == quote:
                                i += 2
                                continue
                            break
                        i += 1
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                i += 1
            # i ahora apunta al char después del ')' de cierre
            tuples.append(sql[body_start:i-1])
        else:
            # Carácter inesperado, avanzar
            i += 1

    return tuples


def _split_sql_values(raw: str) -> list[str | None]:
    """Separa los valores de una tupla SQL respetando strings y paréntesis anidados."""
    values: list[str | None] = []
    current = ""
    in_string = False
    quote_char = ""
    paren_depth = 0
    i = 0
    n = len(raw)

    while i < n:
        ch = raw[i]
        if in_string:
            if ch == "\\" and i + 1 < n:
                current += ch + raw[i + 1]
                i += 2
                continue
            if ch == quote_char:
                # Doble comilla = escape
                if i + 1 < n and raw[i + 1] == quote_char:
                    current += ch + ch
                    i += 2
                    continue
                in_string = False
            current += ch
        else:
            if ch in ("'", '"'):
                in_string = True
                quote_char = ch
                current += ch
            elif ch == "(":
                paren_depth += 1
                current += ch
            elif ch == ")":
                paren_depth -= 1
                current += ch
            elif ch == "," and paren_depth == 0:
                values.append(_clean_sql_value(current.strip()))
                current = ""
                i += 1
                continue
            else:
                current += ch
        i += 1

    # Último valor
    if current.strip():
        values.append(_clean_sql_value(current.strip()))

    return values


def _clean_sql_value(val: str) -> str | None:
    """Limpia un valor SQL individual."""
    if not val or val.upper() == "NULL":
        return None
    # Quitar comillas envolventes
    if (val.startswith("'") and val.endswith("'")) or \
       (val.startswith('"') and val.endswith('"')):
        val = val[1:-1]
    # Des-escapar
    val = val.replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")
    return val


# ─── Helpers ──────────────────────────────────────────────────────────
def _df_to_dicts(df: pd.DataFrame, max_rows: int = 20) -> list[dict]:
    """Convierte DataFrame a lista de dicts serializables."""
    out = df.head(max_rows).copy()
    for col in out.columns:
        out[col] = out[col].apply(lambda x: str(x) if pd.notna(x) else None)
    return out.to_dict(orient="records")


def _find_column(df: pd.DataFrame, query: str) -> str | None:
    """Busca la columna más probable mencionada en la pregunta."""
    q = query.lower()
    # Coincidencia exacta
    for col in df.columns:
        if col.lower() in q:
            return col
    # Coincidencia parcial
    for col in df.columns:
        tokens = re.split(r"[_\s]+", col.lower())
        for token in tokens:
            if len(token) > 3 and token in q:
                return col
    # Si solo hay una numérica, devolver esa
    numerics = df.select_dtypes(include=["number"]).columns
    if len(numerics) == 1:
        return numerics[0]
    return numerics[0] if len(numerics) > 0 else None


def _find_text_column(df: pd.DataFrame, query: str) -> str | None:
    """Busca columna de texto mencionada en la consulta."""
    q = query.lower()
    for col in df.columns:
        if col.lower() in q and df[col].dtype == object:
            return col
    # Devolver primera columna de texto con cardinalidad razonable
    for col in df.columns:
        if df[col].dtype == object and 2 <= df[col].nunique() <= 100:
            return col
    return df.columns[0] if len(df.columns) > 0 else None


def _find_date_column(df: pd.DataFrame) -> str | None:
    """Busca columna de fecha."""
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            return col
    # Intentar parsear
    for col in df.columns:
        if df[col].dtype == object:
            try:
                pd.to_datetime(df[col].dropna().head(10))
                return col
            except Exception:
                continue
    return None


def _extract_number(text: str) -> int | None:
    """Extrae un número de la pregunta."""
    nums = re.findall(r"\d+", text)
    return int(nums[0]) if nums else None
