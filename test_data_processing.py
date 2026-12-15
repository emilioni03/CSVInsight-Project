"""
Pruebas unitarias para data_processing.py usando pytest.

Ejecutar con:
    python3 -m pytest test_data_processing.py -v
"""

import os
import sqlite3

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


# --------------------------------------------------------------------------- #
# Lectura: codificaciones, delimitadores y casos límite
# --------------------------------------------------------------------------- #

TEXTO_ACENTOS = "nombre;ciudad\nJosé;León\nMaría;Querétaro\nÍñigo;Mérida\n"
NOMBRES = ["José", "María", "Íñigo"]


@pytest.mark.parametrize("codec,esperada", [
    ("utf-8", "utf-8"),
    ("utf-8-sig", "utf-8-sig"),
    ("cp1252", "cp1252"),
    ("iso-8859-1", "cp1252"),  # cp1252 gana el desempate con latin-1
    ("mac_roman", "macroman"),
])
def test_leer_csv_codificaciones_conservan_acentos(tmp_path, codec, esperada):
    ruta = tmp_path / "datos.csv"
    ruta.write_bytes(TEXTO_ACENTOS.encode(codec))
    df, info = fp.leer_csv_con_info(str(ruta))
    assert list(df["nombre"]) == NOMBRES
    assert list(df["ciudad"])[0] == "León"
    assert info["encoding"] == esperada
    assert info["encoding_automatico"] is True


def test_leer_csv_codificacion_manual(tmp_path):
    ruta = tmp_path / "datos.csv"
    ruta.write_bytes(TEXTO_ACENTOS.encode("mac_roman"))
    df, info = fp.leer_csv_con_info(str(ruta), encoding="macroman")
    assert list(df["nombre"]) == NOMBRES
    assert info["encoding_automatico"] is False


def test_leer_csv_codificacion_desconocida(csv_utf8):
    with pytest.raises(ValueError):
        fp.leer_csv_con_info(csv_utf8, encoding="no-existe")


@pytest.mark.parametrize("sep", [",", ";", "\t", "|"])
def test_leer_csv_detecta_separadores(tmp_path, sep):
    ruta = tmp_path / "datos.csv"
    ruta.write_text(sep.join(["a", "b", "c"]) + "\n" + sep.join(["1", "2", "3"]) + "\n", encoding="utf-8")
    df, info = fp.leer_csv_con_info(str(ruta))
    assert info["separador"] == sep
    assert list(df.columns) == ["a", "b", "c"]


def test_leer_csv_separador_respeta_comillas(tmp_path):
    ruta = tmp_path / "datos.csv"
    ruta.write_text('a,b\n"x,y",2\n"z,w",3\n', encoding="utf-8")
    df = fp.leer_csv(str(ruta))
    assert list(df.columns) == ["a", "b"]
    assert df["a"].tolist() == ["x,y", "z,w"]


def test_leer_csv_vacio(tmp_path):
    ruta = tmp_path / "vacio.csv"
    ruta.write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        fp.leer_csv(str(ruta))


def test_leer_csv_solo_encabezado(tmp_path):
    ruta = tmp_path / "header.csv"
    ruta.write_text("a,b,c\n", encoding="utf-8")
    df = fp.leer_csv(str(ruta))
    assert list(df.columns) == ["a", "b", "c"]
    assert df.empty


def test_leer_csv_una_columna(tmp_path):
    ruta = tmp_path / "una.csv"
    ruta.write_text("nombre\nAna\nLuis\n", encoding="utf-8")
    df, info = fp.leer_csv_con_info(str(ruta))
    assert list(df.columns) == ["nombre"]
    assert info["separador"] == ","


# --------------------------------------------------------------------------- #
# Filtros: casos adicionales
# --------------------------------------------------------------------------- #

def test_filtrar_exacto_numerico_acepta_1_como_1_0():
    df = pd.DataFrame({"x": [1.0, 2.0, None]})
    assert len(fp.filtrar_exacto(df, "x", "1")) == 1


def test_filtrar_exacto_nulos_nunca_coinciden():
    df = pd.DataFrame({"x": ["a", None]})
    assert fp.filtrar_exacto(df, "x", "nan").empty


def test_filtrar_rango_minimo_mayor_que_maximo(df_ejemplo):
    with pytest.raises(ValueError):
        fp.filtrar_rango(df_ejemplo, "edad", 50, 10)


def test_filtros_no_modifican_el_original(df_ejemplo):
    copia = df_ejemplo.copy()
    fp.filtrar_exacto(df_ejemplo, "ciudad", "CDMX")
    fp.filtrar_rango(df_ejemplo, "edad", 20, 30)
    pd.testing.assert_frame_equal(df_ejemplo, copia)


# --------------------------------------------------------------------------- #
# Limpieza
# --------------------------------------------------------------------------- #

@pytest.fixture
def df_sucio():
    return pd.DataFrame({
        "region": ["  north ", "North", None, "SOUTH", "south"],
        "monto": [10.0, 10.0, None, 30.0, 50.0],
    })


def test_contar_y_eliminar_duplicados():
    df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
    assert fp.contar_duplicados(df) == 1
    res = fp.eliminar_duplicados(df)
    assert len(res) == 2
    assert len(df) == 3  # el original no cambia


def test_eliminar_duplicados_por_subset_y_conservar_ultimo():
    df = pd.DataFrame({"a": [1, 1], "b": ["x", "y"]})
    res = fp.eliminar_duplicados(df, subset=["a"], conservar="last")
    assert res["b"].tolist() == ["y"]


def test_eliminar_duplicados_parametros_invalidos():
    df = pd.DataFrame({"a": [1]})
    with pytest.raises(ValueError):
        fp.eliminar_duplicados(df, conservar="middle")
    with pytest.raises(ValueError):
        fp.eliminar_duplicados(df, subset=["no_existe"])


def test_tratar_nulos_eliminar_filas(df_sucio):
    res = fp.tratar_nulos(df_sucio, "eliminar_filas")
    assert len(res) == 4
    assert res.isna().sum().sum() == 0


def test_tratar_nulos_rellenar_valor(df_sucio):
    res = fp.tratar_nulos(df_sucio, "rellenar_valor", columnas=["region"], valor="SIN_REGION")
    assert res.loc[2, "region"] == "SIN_REGION"


def test_tratar_nulos_rellenar_valor_numerico_invalido(df_sucio):
    with pytest.raises(ValueError):
        fp.tratar_nulos(df_sucio, "rellenar_valor", columnas=["monto"], valor="abc")


def test_tratar_nulos_media_mediana_moda(df_sucio):
    assert fp.tratar_nulos(df_sucio, "rellenar_media", columnas=["monto"]).loc[2, "monto"] == pytest.approx(25.0)
    assert fp.tratar_nulos(df_sucio, "rellenar_mediana", columnas=["monto"]).loc[2, "monto"] == pytest.approx(20.0)
    assert fp.tratar_nulos(df_sucio, "rellenar_moda", columnas=["monto"]).loc[2, "monto"] == pytest.approx(10.0)


def test_tratar_nulos_estrategia_invalida(df_sucio):
    with pytest.raises(ValueError):
        fp.tratar_nulos(df_sucio, "inventada")


def test_tratar_nulos_media_sin_columnas_numericas(df_sucio):
    with pytest.raises(ValueError):
        fp.tratar_nulos(df_sucio, "rellenar_media", columnas=["region"])


def test_normalizar_texto_titulo_y_espacios(df_sucio):
    res = fp.normalizar_texto(df_sucio, columnas=["region"], caso="titulo")
    assert res["region"].dropna().tolist() == ["North", "North", "South", "South"]
    assert pd.isna(res.loc[2, "region"])  # los nulos se respetan


def test_normalizar_texto_mayusculas_minusculas(df_sucio):
    assert fp.normalizar_texto(df_sucio, ["region"], "mayusculas").loc[0, "region"] == "NORTH"
    assert fp.normalizar_texto(df_sucio, ["region"], "minusculas").loc[3, "region"] == "south"


def test_normalizar_texto_caso_invalido(df_sucio):
    with pytest.raises(ValueError):
        fp.normalizar_texto(df_sucio, caso="alternado")


def test_convertir_tipo_numerico_reporta_fallidos():
    df = pd.DataFrame({"v": ["1", "2", "x", None]})
    res, fallidos = fp.convertir_tipo(df, "v", "numerico")
    assert fallidos == 1  # los nulos originales no cuentan
    assert res["v"].iloc[:2].tolist() == [1.0, 2.0]


def test_convertir_tipo_fecha_con_formato():
    df = pd.DataFrame({"f": ["31/12/2025", "no es fecha"]})
    res, fallidos = fp.convertir_tipo(df, "f", "fecha", formato="%d/%m/%Y")
    assert fallidos == 1
    assert res["f"].iloc[0] == pd.Timestamp("2025-12-31")


def test_convertir_tipo_texto_y_errores():
    df = pd.DataFrame({"n": [1, 2]})
    res, fallidos = fp.convertir_tipo(df, "n", "texto")
    assert res["n"].tolist() == ["1", "2"] and fallidos == 0
    with pytest.raises(ValueError):
        fp.convertir_tipo(df, "n", "binario")
    with pytest.raises(ValueError):
        fp.convertir_tipo(df, "no_existe", "texto")


# --------------------------------------------------------------------------- #
# SQLite
# --------------------------------------------------------------------------- #

def test_exportar_sqlite_crea_tabla_con_los_datos(tmp_path, df_ejemplo):
    db = str(tmp_path / "salida.db")
    fp.exportar_sqlite(df_ejemplo, db, "personas")
    assert fp.tabla_existe(db, "personas")
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT COUNT(*) FROM personas").fetchone()[0] == 5
        assert con.execute("SELECT nombre FROM personas WHERE edad = 19").fetchone()[0] == "Sofía"


def test_exportar_sqlite_reemplaza_o_falla_si_existe(tmp_path, df_ejemplo):
    db = str(tmp_path / "salida.db")
    fp.exportar_sqlite(df_ejemplo, db, "t")
    fp.exportar_sqlite(df_ejemplo.head(2), db, "t")  # reemplaza
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 2
    with pytest.raises(ValueError):
        fp.exportar_sqlite(df_ejemplo, db, "t", reemplazar=False)


@pytest.mark.parametrize("nombre", ["1tabla", "mi tabla", "t;DROP TABLE x", ""])
def test_exportar_sqlite_rechaza_nombres_invalidos(tmp_path, df_ejemplo, nombre):
    with pytest.raises(ValueError):
        fp.exportar_sqlite(df_ejemplo, str(tmp_path / "x.db"), nombre)


def test_exportar_sqlite_sin_datos(tmp_path):
    with pytest.raises(ValueError):
        fp.exportar_sqlite(pd.DataFrame(), str(tmp_path / "x.db"), "t")


def test_tabla_existe_sin_archivo(tmp_path):
    assert fp.tabla_existe(str(tmp_path / "no_hay.db"), "t") is False
