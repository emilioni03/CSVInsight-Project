import pandas as pd
import csv
import chardet

def detectar_separador(archivo_csv):
    # Detecta el delimitador del archivo CSV
    with open(archivo_csv, 'rb') as f:
        result = chardet.detect(f.read())
    encoding = result['encoding']

    with open(archivo_csv, 'r', encoding=encoding) as f:
        dialect = csv.Sniffer().sniff(f.read(1024))
        return dialect.delimiter, encoding

def leer_csv(archivo_csv):
    """Lee un archivo CSV detectando automáticamente el delimitador y codificación."""
    separador, codificacion = detectar_separador(archivo_csv)
    try:
        df = pd.read_csv(archivo_csv, sep=separador, encoding=codificacion)
        return df
    except Exception as e:
        raise ValueError(f"Error al leer el archivo: {e}")

def filtrar_exacto(dataframe, columna, valor):
    """Filtra filas donde el valor de la columna sea exactamente igual al valor dado."""
    if columna not in dataframe.columns:
        raise ValueError("La columna especificada no existe en el DataFrame.")
    return dataframe[dataframe[columna].astype(str) == str(valor)]

def filtrar_rango(dataframe, columna, minimo, maximo):
    """Filtra filas donde el valor esté dentro del rango especificado (inclusive)."""
    if columna not in dataframe.columns:
        raise ValueError("La columna especificada no existe en el DataFrame.")
    try:
        minimo = float(minimo)
        maximo = float(maximo)
    except ValueError:
        raise ValueError("Los valores mínimo y máximo deben ser numéricos.")
    return dataframe[(pd.to_numeric(dataframe[columna], errors='coerce') >= minimo) &
                     (pd.to_numeric(dataframe[columna], errors='coerce') <= maximo)]

def filtrar_completo(dataframe, condiciones):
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
