# Parche: Exportación a SQLite

Agrega estas dos piezas a tu proyecto para cerrar el ciclo ETL (ingest → transform → **load**).

## 1. En `funcionesproto.py`

Agrega este import junto a los existentes:

```python
import sqlite3
```

Y esta función al final del archivo:

```python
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
```

## 2. En `pantalla-proto.py`

Agrega un botón "Exportar a SQLite" junto a tus botones existentes (donde tengas "Guardar CSV"):

```python
ttk.Button(
    buttons_frame,  # o el frame donde tengas tus botones del sidebar
    text="Exportar a SQLite",
    style="Sidebar.TButton",
    command=self.exportar_sqlite,
).pack(fill="x", padx=25, pady=8)
```

Y agrega este método dentro de la clase `VentanaPrincipal` (cerca de `guardar_csv`):

```python
def exportar_sqlite(self):
    """Exporta el DataFrame actual a una base de datos SQLite."""
    if self.df is None or self.df.empty:
        messagebox.showwarning("Advertencia", "No hay datos para exportar.")
        return

    ruta = filedialog.asksaveasfilename(
        defaultextension=".db",
        filetypes=[("Base de datos SQLite", "*.db")],
    )
    if not ruta:
        return

    nombre_tabla = tk.simpledialog.askstring(
        "Nombre de tabla",
        "Nombre de la tabla en la base de datos:",
        initialvalue="datos_filtrados",
    )
    if not nombre_tabla:
        return

    try:
        funcionesproto.exportar_sqlite(self.df, ruta, nombre_tabla)
        messagebox.showinfo("Éxito", f"Datos exportados a '{ruta}' en la tabla '{nombre_tabla}'.")
    except ValueError as e:
        messagebox.showerror("Error", str(e))
```

**Nota:** `simpledialog` necesita un import adicional. Agrega esto junto a tus imports de tkinter:

```python
from tkinter import simpledialog
```

## Por qué esto importa para tu portafolio

Con esta pieza, el proyecto ya no es solo "leer y filtrar CSV" — es un flujo completo de **ingesta (CSV) → transformación (filtros) → carga (SQLite)**, que es exactamente el patrón ETL que se espera ver en un portafolio de data engineering. Además, conecta directamente con tu experiencia en Snowflake/SQL Server: puedes mencionar en el CV que el mismo patrón es extensible a un data warehouse real reemplazando `sqlite3.connect()` por un conector de Snowflake.
