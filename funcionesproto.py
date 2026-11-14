"""
Módulo de lógica de datos para CSVInsight.

Incluye:
  - Lectura robusta de CSV: detección de codificación y separador a partir de
    una muestra del archivo, con una sola lectura completa (compatibilidad
    Windows / macOS).
  - Filtros exacto, por rango y combinado.
  - Limpieza: duplicados, nulos, normalización de texto y conversión de tipos.
  - Reporte de calidad y exportación a SQLite.

Todas las funciones devuelven un DataFrame nuevo; nunca modifican el original.
"""

import codecs
import csv
import logging
import math
import os
import re
import sqlite3
from collections import Counter
from contextlib import closing
from typing import Any, Dict, List, Optional, Sequence, Tuple

import chardet
import pandas as pd

logger = logging.getLogger(__name__)

# Codificaciones que el usuario puede elegir manualmente.
ENCODINGS_SOPORTADAS = ["utf-8", "utf-8-sig", "cp1252", "iso-8859-1", "macroman"]
# Codificaciones de un byte entre las que la heurística decide. El orden es el
# desempate: cp1252 primero porque es un superconjunto imprimible de latin-1.
_ENCODINGS_UN_BYTE = ["cp1252", "iso-8859-1", "macroman"]
SEPARADORES = [",", ";", "\t", "|"]

_BYTES_MUESTRA = 256 * 1024
_MAX_LINEAS_MUESTRA = 100
# Letras y símbolos que esperamos ver en datos en español/portugués/francés.
_CARACTERES_PLAUSIBLES = set("áéíóúüñÁÉÍÓÚÜÑ¿¡àèìòùÀÈÌÒÙâêîôûÂÊÎÔÛãõÃÕçÇäëïöÄËÏÖß°ºª€")
_NOMBRE_TABLA = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

ESTRATEGIAS_NULOS = (
    "eliminar_filas", "rellenar_valor", "rellenar_media",
    "rellenar_mediana", "rellenar_moda",
)
CASOS_TEXTO = ("titulo", "mayusculas", "minusculas")
TIPOS_CONVERSION = ("numerico", "fecha", "texto")


# --------------------------------------------------------------------------- #
# Utilidades internas
# --------------------------------------------------------------------------- #

def _validar_columna(dataframe: pd.DataFrame, columna: Any) -> None:
    if columna not in dataframe.columns:
        raise ValueError("La columna especificada no existe en el DataFrame.")


def _validar_columnas(dataframe: pd.DataFrame, columnas: Optional[Sequence[str]]) -> None:
    for columna in columnas or []:
        _validar_columna(dataframe, columna)


def _es_numerica(serie: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(serie) and not pd.api.types.is_bool_dtype(serie)


def _es_texto(serie: pd.Series) -> bool:
    return pd.api.types.is_string_dtype(serie) or pd.api.types.is_object_dtype(serie)


# --------------------------------------------------------------------------- #
# Lectura de CSV
# --------------------------------------------------------------------------- #

def _leer_muestra(archivo_csv: str) -> Tuple[bytes, bool]:
    """Lee el inicio del archivo. Devuelve (bytes, fue_truncado)."""
    try:
        with open(archivo_csv, "rb") as f:
            muestra = f.read(_BYTES_MUESTRA + 1)
    except FileNotFoundError:
        raise ValueError(f"El archivo no existe: {archivo_csv}") from None
    except OSError as e:
        raise ValueError(f"No se pudo abrir el archivo '{archivo_csv}': {e}") from e
    truncado = len(muestra) > _BYTES_MUESTRA
    return muestra[:_BYTES_MUESTRA], truncado


def _decodificar(muestra: bytes, encoding: str) -> Optional[str]:
    """Decodifica la muestra de forma estricta; None si no es válida.

    Usa un decodificador incremental para tolerar que la muestra termine a la
    mitad de un carácter multibyte (UTF-8).
    """
    try:
        decodificador = codecs.getincrementaldecoder(encoding)(errors="strict")
        return decodificador.decode(muestra, final=False)
    except UnicodeDecodeError:
        return None


def _puntaje_plausibilidad(texto: str) -> float:
    """Qué tan 'natural' se ve el texto no-ASCII (más alto = mejor).

    Suma los caracteres esperados en español y resta los caracteres de control
    C1 (U+0080-U+009F), señal típica de decodificar con la codificación
    equivocada (p. ej. un archivo macroman leído como latin-1).
    """
    no_ascii = [c for c in texto if ord(c) > 127]
    if not no_ascii:
        return 0.0
    plausibles = sum(1 for c in no_ascii if c in _CARACTERES_PLAUSIBLES)
    controles = sum(1 for c in no_ascii if 0x80 <= ord(c) <= 0x9F)
    return (plausibles - 2 * controles) / len(no_ascii)


def _elegir_codificacion_un_byte(muestra: bytes) -> str:
    candidatos = []
    for indice, encoding in enumerate(_ENCODINGS_UN_BYTE):
        texto = _decodificar(muestra, encoding)
        if texto is not None:
            candidatos.append((_puntaje_plausibilidad(texto), -indice, encoding))
    puntaje, _, mejor = max(candidatos)  # iso-8859-1 siempre decodifica

    if puntaje <= 0:
        # Nada se ve plausible (p. ej. otro alfabeto): último recurso, chardet.
        sugerido = chardet.detect(muestra)
        if sugerido.get("encoding") and (sugerido.get("confidence") or 0) >= 0.5:
            logger.info("Codificación sugerida por chardet: %s", sugerido)
            return sugerido["encoding"]
    return mejor


def _detectar_encoding_muestra(muestra: bytes) -> str:
    if muestra.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    if _decodificar(muestra, "utf-8") is not None:
        return "utf-8"
    return _elegir_codificacion_un_byte(muestra)


def _inferir_separador(texto: str, truncado: bool) -> str:
    """Elige el separador cuya cantidad de columnas sea más consistente.

    Respeta comillas (usa csv.reader). Ante empate de consistencia gana el que
    produce más columnas; un archivo de una sola columna devuelve ','.
    """
    lineas = texto.splitlines()
    if truncado and len(lineas) > 1:
        lineas = lineas[:-1]  # la última puede estar cortada
    lineas = [linea for linea in lineas if linea.strip()][:_MAX_LINEAS_MUESTRA]
    if not lineas:
        return ","

    mejor_clave, mejor_sep = (0.0, 0), ","
    for separador in SEPARADORES:
        try:
            conteos = [len(fila) for fila in csv.reader(lineas, delimiter=separador)]
        except csv.Error:
            continue
        columnas, frecuencia = Counter(conteos).most_common(1)[0]
        if columnas < 2:
            continue
        clave = (round(frecuencia / len(conteos), 2), columnas)
        if clave > mejor_clave:
            mejor_clave, mejor_sep = clave, separador
    return mejor_sep


def detectar_formato(archivo_csv: str) -> Tuple[str, str]:
    """Devuelve (codificación, separador) detectados a partir de una muestra."""
    muestra, truncado = _leer_muestra(archivo_csv)
    encoding = _detectar_encoding_muestra(muestra)
    texto = _decodificar(muestra, encoding) or ""
    return encoding, _inferir_separador(texto, truncado)


def leer_csv_con_info(
    archivo_csv: str,
    encoding: Optional[str] = None,
    separador: Optional[str] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:

    
    """
    Lee un CSV detectando codificación y separador (o usando los indicados) y
    devuelve (DataFrame, info). El archivo completo se lee UNA sola vez.

    encoding / separador: si se indican, se respetan sin detección automática.
    Lanza ValueError con un mensaje claro si no se puede leer.
    """
    muestra, truncado = _leer_muestra(archivo_csv)
    encoding_auto = encoding is None
    if encoding is None:
        encoding = _detectar_encoding_muestra(muestra)
    else:
        try:
            codecs.lookup(encoding)
        except LookupError:
            raise ValueError(f"Codificación desconocida: '{encoding}'") from None

    if separador is None:
        texto = _decodificar(muestra, encoding)
        separador = _inferir_separador(texto, truncado) if texto is not None else ","

    def _leer(enc: str) -> pd.DataFrame:
        return pd.read_csv(archivo_csv, sep=separador, encoding=enc)

    try:
        try:
            df = _leer(encoding)
        except UnicodeDecodeError:
            if not (encoding_auto and encoding in ("utf-8", "utf-8-sig")):
                raise
            # La muestra era UTF-8 válido pero el resto del archivo no:
            # decidimos con el archivo completo.
            with open(archivo_csv, "rb") as f:
                encoding = _elegir_codificacion_un_byte(f.read())
            logger.warning("El archivo no es UTF-8 completo; se usará '%s'.", encoding)
            df = _leer(encoding)
    except UnicodeDecodeError as e:
        raise ValueError(
            f"El archivo no se puede decodificar como '{encoding}'. "
            "Prueba con otra codificación."
        ) from e
    except pd.errors.EmptyDataError:
        raise ValueError("El archivo está vacío.") from None
    except (pd.errors.ParserError, csv.Error) as e:
        raise ValueError(
            f"No se pudo interpretar el archivo con separador '{separador}': {e}"
        ) from e

    info = {
        "encoding": encoding,
        "separador": separador,
        "encoding_automatico": encoding_auto,
        "filas": len(df),
        "columnas": len(df.columns),
    }
    logger.info("CSV leído. Encoding='%s' separador=%r filas=%d columnas=%d",
                encoding, separador, len(df), len(df.columns))
    return df, info


def leer_csv(
    archivo_csv: str,
    encoding: Optional[str] = None,
    separador: Optional[str] = None,
) -> pd.DataFrame:
    """Igual que leer_csv_con_info pero devuelve solo el DataFrame."""
    return leer_csv_con_info(archivo_csv, encoding, separador)[0]


# Filtros

def filtrar_exacto(dataframe: pd.DataFrame, columna: str, valor: str) -> pd.DataFrame:
    """
    Filtra filas donde el valor de la columna sea exactamente igual al valor dado.

    En columnas numéricas compara numéricamente (así '1' coincide con 1.0).
    Los nulos nunca coinciden.
    """
    _validar_columna(dataframe, columna)
    serie = dataframe[columna]

    mascara = None
    if _es_numerica(serie):
        try:
            mascara = serie == float(str(valor).strip())
        except ValueError:
            mascara = None
    if mascara is None:
        mascara = serie.notna() & (serie.astype(str) == str(valor))

    resultado = dataframe[mascara]
    logger.info("Filtro exacto aplicado: columna='%s' valor='%s' -> %d filas",
                columna, valor, len(resultado))
    return resultado


def filtrar_rango(dataframe: pd.DataFrame, columna: str, minimo: Any, maximo: Any) -> pd.DataFrame:
    """Filtra filas donde el valor esté dentro del rango especificado (inclusive)."""
    _validar_columna(dataframe, columna)
    try:
        minimo = float(minimo)
        maximo = float(maximo)
    except (TypeError, ValueError):
        raise ValueError("Los valores mínimo y máximo deben ser numéricos.") from None
    if math.isnan(minimo) or math.isnan(maximo):
        raise ValueError("Los valores mínimo y máximo deben ser numéricos.")
    if minimo > maximo:
        raise ValueError("El valor mínimo no puede ser mayor que el máximo.")

    serie_num = pd.to_numeric(dataframe[columna], errors="coerce")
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
            df_filtrado = filtrar_exacto(df_filtrado, columna, condicion.get("valor", ""))
        elif tipo == "rango":
            df_filtrado = filtrar_rango(
                df_filtrado, columna, condicion.get("min", ""), condicion.get("max", "")
            )
        else:
            raise ValueError(f"Tipo de filtro no reconocido: {tipo}")

    return df_filtrado


# Limpieza
#  #

def contar_duplicados(dataframe: pd.DataFrame, subset: Optional[Sequence[str]] = None) -> int:
    """Cuenta filas duplicadas (sin contar la primera aparición)."""
    _validar_columnas(dataframe, subset)
    return int(dataframe.duplicated(subset=list(subset) if subset else None).sum())


def eliminar_duplicados(
    dataframe: pd.DataFrame,
    subset: Optional[Sequence[str]] = None,
    conservar: str = "first",
) -> pd.DataFrame:
    """Elimina filas duplicadas (completas, o solo por las columnas de `subset`)."""
    _validar_columnas(dataframe, subset)
    if conservar not in ("first", "last"):
        raise ValueError("'conservar' debe ser 'first' o 'last'.")
    resultado = dataframe.drop_duplicates(
        subset=list(subset) if subset else None, keep=conservar
    ).reset_index(drop=True)
    logger.info("Duplicados eliminados: %d (quedan %d filas)",
                len(dataframe) - len(resultado), len(resultado))
    return resultado


def tratar_nulos(
    dataframe: pd.DataFrame,
    estrategia: str,
    columnas: Optional[Sequence[str]] = None,
    valor: Optional[str] = None,
) -> pd.DataFrame:
    
    """
    Trata valores nulos.

    estrategia: 'eliminar_filas' | 'rellenar_valor' | 'rellenar_media' |
                'rellenar_mediana' | 'rellenar_moda'
    columnas:   columnas a tratar (None = todas).
    valor:      requerido en 'rellenar_valor'; en columnas numéricas debe ser un número.
    """
    if estrategia not in ESTRATEGIAS_NULOS:
        raise ValueError(f"Estrategia no reconocida: {estrategia}")
    _validar_columnas(dataframe, columnas)
    columnas = list(columnas) if columnas else list(dataframe.columns)
    nulos_antes = int(dataframe[columnas].isna().sum().sum())

    if estrategia == "eliminar_filas":
        resultado = dataframe.dropna(subset=columnas).reset_index(drop=True)
        logger.info("Filas con nulos eliminadas: %d", len(dataframe) - len(resultado))
        return resultado

    resultado = dataframe.copy()

    if estrategia == "rellenar_valor":
        if valor is None or str(valor) == "":
            raise ValueError("Debes indicar el valor con el que rellenar.")
        for col in columnas:
            relleno: Any = valor
            if _es_numerica(resultado[col]):
                try:
                    relleno = float(valor)
                except ValueError:
                    raise ValueError(
                        f"La columna '{col}' es numérica y '{valor}' no es un número."
                    ) from None
            resultado[col] = resultado[col].fillna(relleno)

    elif estrategia in ("rellenar_media", "rellenar_mediana"):
        numericas = [c for c in columnas if _es_numerica(resultado[c])]
        if not numericas:
            raise ValueError("Esta estrategia requiere al menos una columna numérica.")
        omitidas = [c for c in columnas if c not in numericas]
        if omitidas:
            logger.warning("Columnas no numéricas omitidas: %s", omitidas)
        for col in numericas:
            estadistico = (resultado[col].mean() if estrategia == "rellenar_media"
                           else resultado[col].median())
            resultado[col] = resultado[col].fillna(estadistico)

    else:  # rellenar_moda
        for col in columnas:
            moda = resultado[col].mode(dropna=True)
            if not moda.empty:
                resultado[col] = resultado[col].fillna(moda.iloc[0])

    nulos_despues = int(resultado[columnas].isna().sum().sum())
    logger.info("Nulos tratados (%s): %d -> %d", estrategia, nulos_antes, nulos_despues)
    return resultado


def normalizar_texto(
    dataframe: pd.DataFrame,
    columnas: Optional[Sequence[str]] = None,
    caso: Optional[str] = "titulo",
    quitar_espacios: bool = True,
) -> pd.DataFrame:
    """
    Normaliza columnas de texto: quita espacios sobrantes (inicio, fin y
    repetidos) y unifica mayúsculas/minúsculas.

    caso: 'titulo' | 'mayusculas' | 'minusculas' | None (no cambia el caso).
    columnas: None = todas las columnas de texto. Los nulos se respetan.
    """
    if caso is not None and caso not in CASOS_TEXTO:
        raise ValueError(f"Caso no reconocido: {caso}")
    _validar_columnas(dataframe, columnas)
    if columnas:
        objetivo = list(columnas)
    else:
        objetivo = [c for c in dataframe.columns if _es_texto(dataframe[c])]

    def _normalizar(x: Any) -> Any:
        if not isinstance(x, str):
            return x
        if quitar_espacios:
            x = re.sub(r"\s+", " ", x.strip())
        if caso == "titulo":
            x = x.title()
        elif caso == "mayusculas":
            x = x.upper()
        elif caso == "minusculas":
            x = x.lower()
        return x

    resultado = dataframe.copy()
    cambios = 0
    for col in objetivo:
        nueva = resultado[col].map(_normalizar)
        cambios += int(((nueva != resultado[col]) & resultado[col].notna()).sum())
        resultado[col] = nueva
    logger.info("Texto normalizado en %d columnas (%d celdas modificadas)",
                len(objetivo), cambios)
    return resultado


def convertir_tipo(
    dataframe: pd.DataFrame,
    columna: str,
    tipo: str,
    formato: Optional[str] = None,
) -> Tuple[pd.DataFrame, int]:
    """
    Convierte una columna a 'numerico', 'fecha' o 'texto'.

    Los valores que no se pueden convertir pasan a nulo. Devuelve
    (DataFrame, cantidad_de_valores_que_no_se_pudieron_convertir).
    formato: formato de fecha opcional, p. ej. '%d/%m/%Y'.
    """
    if tipo not in TIPOS_CONVERSION:
        raise ValueError(f"Tipo no reconocido: {tipo}")
    _validar_columna(dataframe, columna)

    original = dataframe[columna]
    if tipo == "numerico":
        convertida = pd.to_numeric(original, errors="coerce")
    elif tipo == "fecha":
        convertida = pd.to_datetime(original, errors="coerce", format=formato)
    else:
        convertida = original.astype(object).where(original.notna(), None).map(
            lambda x: x if x is None else str(x)
        )

    fallidos = int((original.notna() & convertida.isna()).sum())
    resultado = dataframe.copy()
    resultado[columna] = convertida
    logger.info("Columna '%s' convertida a %s (%d valores no convertibles)",
                columna, tipo, fallidos)
    return resultado, fallidos



# Reporte y exportación

def reporte_calidad(dataframe: pd.DataFrame) -> pd.DataFrame:
    """
    Genera un reporte rápido de calidad de datos por columna:
    tipo de dato, cantidad de nulos y % de nulos. Los duplicados exactos se
    obtienen con contar_duplicados().
    """
    reporte = pd.DataFrame({
        "columna": dataframe.columns,
        "tipo": [str(dataframe[c].dtype) for c in dataframe.columns],
        "nulos": [int(dataframe[c].isna().sum()) for c in dataframe.columns],
        "porcentaje_nulos": [
            round(dataframe[c].isna().mean() * 100, 2) for c in dataframe.columns
        ],
    })
    logger.info("Reporte de calidad generado. Filas duplicadas totales: %d",
                contar_duplicados(dataframe))
    return reporte


def tabla_existe(ruta_db: str, nombre_tabla: str) -> bool:
    """Indica si la tabla ya existe en la base SQLite (False si no existe el archivo)."""
    if not os.path.exists(ruta_db):
        return False
    try:
        with closing(sqlite3.connect(ruta_db)) as con:
            fila = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (nombre_tabla,),
            ).fetchone()
        return fila is not None
    except sqlite3.Error:
        return False


def exportar_sqlite(
    dataframe: pd.DataFrame,
    ruta_db: str,
    nombre_tabla: str = "datos_filtrados",
    reemplazar: bool = True,
) -> None:
    """
    Exporta un DataFrame a una base de datos SQLite.

    reemplazar=True sustituye la tabla si existe; con False lanza ValueError.
    El nombre de la tabla debe ser un identificador simple (letras, números, _).
    """
    if dataframe is None or dataframe.empty:
        raise ValueError("No hay datos para exportar.")
    if not _NOMBRE_TABLA.match(nombre_tabla or ""):
        raise ValueError(
            "Nombre de tabla inválido: usa letras, números y guion bajo, "
            "sin empezar con número."
        )

    try:
        with closing(sqlite3.connect(ruta_db)) as conexion:
            dataframe.to_sql(
                nombre_tabla, conexion,
                if_exists="replace" if reemplazar else "fail", index=False,
            )
    except sqlite3.Error as e:
        logger.error("Error al exportar a SQLite: %s", e)
        raise ValueError(f"No se pudo exportar a SQLite: {e}") from e
    except ValueError as e:  # p. ej. la tabla ya existe y reemplazar=False
        logger.error("Error al exportar a SQLite: %s", e)
        raise ValueError(f"No se pudo exportar a SQLite: {e}") from e

    logger.info("Datos exportados a SQLite: '%s' -> tabla '%s' (%d filas)",
                ruta_db, nombre_tabla, len(dataframe))
