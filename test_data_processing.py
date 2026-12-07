"""
Pruebas unitarias para funcionesproto.py usando pytest.

Ejecutar con:
    python3 -m pytest test_funcionesproto.py -v
"""

import os
import tempfile

import pandas as pd
import pytest

import data_processing as fp


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #

@pytest.fixture
def df_ejemplo():
    return pd.DataFrame({
        "nombre": ["Ana", "Luis", "Marta", "Pedro", "Sofía"],
        "edad": [23, 35, 29, 41, 19],
        "ciudad": ["CDMX", "Monterrey", "CDMX", "Guadalajara", "Monterrey"],
    })


@pytest.fixture
def csv_utf8(tmp_path):
    ruta = tmp_path / "datos_utf8.csv"
    ruta.write_text("nombre,edad\nAna,23\nLuis,35\n", encoding="utf-8")
    return str(ruta)


@pytest.fixture
def csv_latin1(tmp_path):
    ruta = tmp_path / "datos_latin1.csv"
    contenido = "nombre,ciudad\nJosé,León\nAndrés,Íñigo\n"
    ruta.write_bytes(contenido.encode("iso-8859-1"))
    return str(ruta)


@pytest.fixture
def csv_punto_coma(tmp_path):
    ruta = tmp_path / "datos_semicolon.csv"
    ruta.write_text("nombre;edad\nAna;23\nLuis;35\n", encoding="utf-8")
    return str(ruta)


# --------------------------------------------------------------------------- #
# leer_csv
# --------------------------------------------------------------------------- #

def test_leer_csv_utf8(csv_utf8):
    df = fp.leer_csv(csv_utf8)
    assert list(df.columns) == ["nombre", "edad"]
    assert len(df) == 2


def test_leer_csv_latin1(csv_latin1):
    df = fp.leer_csv(csv_latin1)
    assert len(df) == 2
    assert "nombre" in df.columns


def test_leer_csv_separador_punto_y_coma(csv_punto_coma):
    df = fp.leer_csv(csv_punto_coma)
    assert list(df.columns) == ["nombre", "edad"]
    assert len(df) == 2


def test_leer_csv_archivo_inexistente():
    with pytest.raises(ValueError):
        fp.leer_csv("archivo_que_no_existe_12345.csv")


# --------------------------------------------------------------------------- #
# filtrar_exacto
# --------------------------------------------------------------------------- #

def test_filtrar_exacto_encuentra_coincidencias(df_ejemplo):
    resultado = fp.filtrar_exacto(df_ejemplo, "ciudad", "CDMX")
    assert len(resultado) == 2
    assert set(resultado["nombre"]) == {"Ana", "Marta"}


def test_filtrar_exacto_sin_coincidencias(df_ejemplo):
    resultado = fp.filtrar_exacto(df_ejemplo, "ciudad", "Cancún")
    assert resultado.empty


def test_filtrar_exacto_columna_inexistente(df_ejemplo):
    with pytest.raises(ValueError):
        fp.filtrar_exacto(df_ejemplo, "pais", "México")


# --------------------------------------------------------------------------- #
# filtrar_rango
# --------------------------------------------------------------------------- #

def test_filtrar_rango_dentro_de_limites(df_ejemplo):
    resultado = fp.filtrar_rango(df_ejemplo, "edad", 20, 35)
    assert len(resultado) == 3
    assert set(resultado["nombre"]) == {"Ana", "Luis", "Marta"}


def test_filtrar_rango_valores_limite_inclusive(df_ejemplo):
    resultado = fp.filtrar_rango(df_ejemplo, "edad", 19, 19)
    assert len(resultado) == 1
    assert resultado.iloc[0]["nombre"] == "Sofía"


def test_filtrar_rango_sin_resultados(df_ejemplo):
    resultado = fp.filtrar_rango(df_ejemplo, "edad", 100, 200)
    assert resultado.empty


def test_filtrar_rango_valores_no_numericos(df_ejemplo):
    with pytest.raises(ValueError):
        fp.filtrar_rango(df_ejemplo, "edad", "abc", 30)


def test_filtrar_rango_columna_inexistente(df_ejemplo):
    with pytest.raises(ValueError):
        fp.filtrar_rango(df_ejemplo, "salario", 0, 100)


# --------------------------------------------------------------------------- #
# filtrar_completo
# --------------------------------------------------------------------------- #

def test_filtrar_completo_combina_condiciones(df_ejemplo):
    condiciones = [
        {"columna": "ciudad", "tipo": "exacto", "valor": "CDMX"},
        {"columna": "edad", "tipo": "rango", "min": 25, "max": 40},
    ]
    resultado = fp.filtrar_completo(df_ejemplo, condiciones)
    assert len(resultado) == 1
    assert resultado.iloc[0]["nombre"] == "Marta"


def test_filtrar_completo_tipo_invalido(df_ejemplo):
    condiciones = [{"columna": "edad", "tipo": "no_existe", "valor": "1"}]
    with pytest.raises(ValueError):
        fp.filtrar_completo(df_ejemplo, condiciones)


# --------------------------------------------------------------------------- #
# reporte_calidad
# --------------------------------------------------------------------------- #

def test_reporte_calidad_estructura(df_ejemplo):
    reporte = fp.reporte_calidad(df_ejemplo)
    assert list(reporte.columns) == ["columna", "tipo", "nulos", "porcentaje_nulos"]
    assert len(reporte) == len(df_ejemplo.columns)


def test_reporte_calidad_detecta_nulos():
    df_con_nulos = pd.DataFrame({"a": [1, None, 3], "b": [1, 2, 3]})
    reporte = fp.reporte_calidad(df_con_nulos)
    fila_a = reporte[reporte["columna"] == "a"].iloc[0]
    assert fila_a["nulos"] == 1
    assert fila_a["porcentaje_nulos"] == pytest.approx(33.33, rel=0.01)
