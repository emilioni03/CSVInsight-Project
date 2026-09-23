"""
Módulo de lógica de datos para CSVInsight.
Incluye lectura robusta de archivos CSV (multi-encoding, pensado para
compatibilidad entre Windows y macOS) y funciones de filtrado exacto,
por rango y combinado sobre DataFrames de pandas.
"""

import csv
import logging
from typing import List, Dict, Any, Optional, Tuple
import sqlite3
import pandas as pd
import chardet

logger = logging.getLogger(__name__)


def detectar_separador(archivo_csv: str) -> Tuple[str, Optional[str]]:
    """Detecta el delimitador y la codificación de un archivo CSV."""
    with open(archivo_csv, 'rb') as f:
        result = chardet.detect(f.read())
        encoding = result.get('encoding')

    with open(archivo_csv, 'r', encoding=encoding) as f:
        dialect = csv.Sniffer().sniff(f.read(1024))

    logger.debug("Separador detectado: '%s' | Encoding: %s", dialect.delimiter, encoding)
    return dialect.delimiter, encoding


def leer_csv(archivo_csv: str) -> pd.DataFrame:
    """
    Lee un archivo CSV probando múltiples combinaciones de encoding y
    separador (necesario para archivos exportados desde macOS que usan
    codificaciones distintas a las de Windows, como macroman).
    """
    encodings = ['utf-8', 'utf-8-sig', 'iso-8859-1', 'windows-1252', 'macroman']
    separators = [',', ';', '\t', '|']

    for encoding in encodings:
        for separator in separators:
            try:
                df = pd.read_csv(archivo_csv, sep=separator, encoding=encoding)
            except (UnicodeDecodeError, pd.errors.ParserError, csv.Error):
                continue
            except Exception as e:
                logger.debug("Fallo inesperado con encoding=%s sep='%s': %s", encoding, separator, e)
                continue

            if len(df.columns) > 1 and len(df) > 0:
                logger.info("CSV leído correctamente. Encoding='%s' separador='%s'", encoding, separator)
                return df

    try:
        separador, codificacion = detectar_separador(archivo_csv)
        df = pd.read_csv(archivo_csv, sep=separador, encoding=codificacion)
        logger.info("CSV leído vía detección automática. Encoding='%s' separador='%s'", codificacion, separador)
        return df
    except Exception as e:
        logger.error("No se pudo leer el archivo '%s': %s", archivo_csv, e)
        raise ValueError(f"No se pudo leer el archivo con ninguna configuración: {e}")


def filtrar_exacto(dataframe: pd.DataFrame, columna: str, valor: str) -> pd.DataFrame:
    """Filtra filas donde el valor de la columna sea exactamente igual al valor dado."""
    if columna not in dataframe.columns:
        raise ValueError("La columna especificada no existe en el DataFrame.")
    resultado = dataframe[dataframe[columna].astype(str) == str(valor)]
    logger.info("Filtro exacto aplicado: columna='%s' valor='%s' -> %d filas", columna, valor, len(resultado))
    return resultado


def filtrar_rango(dataframe: pd.DataFrame, columna: str, minimo: Any, maximo: Any) -> pd.DataFrame:
    """Filtra filas donde el valor esté dentro del rango especificado (inclusive)."""
    if columna not in dataframe.columns:
        raise ValueError("La columna especificada no existe en el DataFrame.")
    try:
        minimo = float(minimo)
        maximo = float(maximo)
    except ValueError:
        raise ValueError("Los valores mínimo y máximo deben ser numéricos.")

    serie_num = pd.to_numeric(dataframe[columna], errors='coerce')
    resultado = dataframe[(serie_num >= minimo) & (serie_num <= maximo)]
    logger.info("Filtro por rango aplicado: columna='%s' [%s, %s] -> %d filas",
                columna, minimo, maximo, len(resultado))
    return resultado


def filtrar_completo(dataframe: pd.DataFrame, condiciones: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    Aplica múltiples condiciones de filtrado en cadena.

    condiciones: lista de diccionarios con:
        "columna": str,
        "tipo": "exacto" o "rango",
        "valor": str (si exacto),
        "min": str (si rango),
        "max": str (si rango)
    """
    df_filtrado = dataframe.copy()

    for condicion in condiciones:
        columna = condicion.get("columna")
        tipo = condicion.get("tipo")

        if tipo == "exacto":
            valor = condicion.get("valor", "")
            df_filtrado = filtrar_exacto(df_filtrado, columna, valor)
        elif tipo == "rango":
            minimo = condicion.get("min", "")
            maximo = condicion.get("max", "")
            df_filtrado = filtrar_rango(df_filtrado, columna, minimo, maximo)
        else:
            raise ValueError(f"Tipo de filtro no reconocido: {tipo}")

    return df_filtrado


def reporte_calidad(dataframe: pd.DataFrame) -> pd.DataFrame:
    """
    Genera un reporte rápido de calidad de datos por columna:
    tipo de dato, cantidad de nulos, % de nulos y duplicados exactos.
    """
    reporte = pd.DataFrame({
        "columna": dataframe.columns,
        "tipo": [str(dataframe[c].dtype) for c in dataframe.columns],
        "nulos": [dataframe[c].isna().sum() for c in dataframe.columns],
        "porcentaje_nulos": [
            round(dataframe[c].isna().mean() * 100, 2) for c in dataframe.columns
        ],
    })
    duplicados = dataframe.duplicated().sum()
    logger.info("Reporte de calidad generado. Filas duplicadas totales: %d", duplicados)
    return reporte

def exportar_sqlite(dataframe: pd.DataFrame, ruta_db: str, nombre_tabla: str = "datos_filtrados") -> None:
    """
    Exporta un DataFrame a una base de datos SQLite.
    Si la tabla ya existe, la reemplaza (if_exists='replace').
    """
    if dataframe is None or dataframe.empty:
        raise ValueError("No hay datos para exportar.")

    try:
        conexion = sqlite3.connect(ruta_db)
        dataframe.to_sql(nombre_tabla, conexion, if_exists="replace", index=False)
        conexion.close()
        logger.info(
            "Datos exportados a SQLite: '%s' -> tabla '%s' (%d filas)",
            ruta_db, nombre_tabla, len(dataframe),
        )
    except sqlite3.Error as e:
        logger.error("Error al exportar a SQLite: %s", e)
        raise ValueError(f"No se pudo exportar a SQLite: {e}")