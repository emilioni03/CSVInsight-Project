"""
Interfaz gráfica (Tkinter) de CSVInsight.

Lectura de CSV  filtros, limpieza de datos, reporte de calidad y exportación a CSV / SQLite. Todos los cambios se
pueden deshacer. La tabla muestra solo una vista previa de las primeras filas
para que archivos grandes no congelen la ventana; los datos completos son los
que se filtran, limpian y exportan.
"""

import logging
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import simpledialog

import pandas as pd

import data_processing

logger = logging.getLogger(__name__)

RUTA_LOG = "csvinsight.log"
MAX_FILAS_VISTA = 1000   # filas que se dibujan en la tabla
MAX_HISTORIAL = 10       # pasos que se pueden deshacer

# Paleta de colores 
COLOR_FONDO = "#eef3fb"
COLOR_PANEL = "#1f2d3d"
COLOR_PANEL_TEXTO = "#ffffff"
COLOR_ACENTO = "#2f80ed"
COLOR_ACENTO_HOVER = "#1c64d1"
COLOR_FILA_PAR = "#f5f8fc"
COLOR_FILA_IMPAR = "#ffffff"
COLOR_HEADER_BG = "#2f80ed"
COLOR_HEADER_FG = "#ffffff"
FUENTE_BASE = ("Segoe UI", 10)
FUENTE_TITULO = ("Segoe UI", 11, "bold")

ESTRATEGIAS_NULOS_GUI = {
    "Eliminar filas con nulos": "eliminar_filas",
    "Rellenar con un valor": "rellenar_valor",
    "Rellenar con la media": "rellenar_media",
    "Rellenar con la mediana": "rellenar_mediana",
    "Rellenar con la moda": "rellenar_moda",
}
CASOS_TEXTO_GUI = {
    "Título": "titulo",
    "MAYÚSCULAS": "mayusculas",
    "minúsculas": "minusculas",
    "No cambiar": None,
}
TIPOS_GUI = {"Numérico": "numerico", "Fecha": "fecha", "Texto": "texto"}
TODAS = "(Todas)"
TODAS_TEXTO = "(Todas las de texto)"


def configurar_logging():
    """Log a consola y a archivo (csvinsight.log) para tratar temas de trazabilidad."""
    manejadores = [logging.StreamHandler()]
    try:
        manejadores.append(logging.FileHandler(RUTA_LOG, encoding="utf-8"))
    except OSError:
        pass  # sin permisos de escritura
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=manejadores,
    )


class VentanaPrincipal(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CSVInsight")
        self.geometry("1100x680")
        self.minsize(800, 600)
        self.configure(bg=COLOR_FONDO)

        self.df: pd.DataFrame | None = None
        self.df_original: pd.DataFrame | None = None
        self.historial: list[pd.DataFrame] = []
        self.column_ratios: dict[str, float] = {}

        self.configurar_estilo()
        self.crear_widgets()

    # Configuracion de Estilos
    def configurar_estilo(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            logger.warning("Tema seleccionado no disponible, usando el tema por defecto.")

        style.configure(
            "Treeview",
            background=COLOR_FILA_IMPAR,
            fieldbackground=COLOR_FILA_IMPAR,
            foreground="#1a1a1a",
            rowheight=26,
            font=FUENTE_BASE,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background=COLOR_HEADER_BG,
            foreground=COLOR_HEADER_FG,
            font=FUENTE_TITULO,
            relief="flat",
        )
        style.map("Treeview.Heading", background=[("active", COLOR_ACENTO_HOVER)])
        style.map(
            "Treeview",
            background=[("selected", COLOR_ACENTO)],
            foreground=[("selected", "white")],
        )

        style.configure(
            "Accent.TButton",
            background=COLOR_ACENTO,
            foreground="white",
            font=FUENTE_BASE,
            padding=6,
            borderwidth=0,
        )
        style.map("Accent.TButton", background=[("active", COLOR_ACENTO_HOVER)])

    # Construcción de la interfaz
    def crear_widgets(self):
        panel_izquierdo = tk.Frame(self, bg=COLOR_PANEL, width=220)
        panel_izquierdo.pack(side="left", fill="y")
        panel_izquierdo.pack_propagate(False)

        tk.Label(
            panel_izquierdo, text="CSVInsight", bg=COLOR_PANEL, fg=COLOR_PANEL_TEXTO,
            font=("Segoe UI", 14, "bold"), pady=12,
        ).pack(fill="x")

        tk.Label(
            panel_izquierdo, text="Codificación al abrir:", bg=COLOR_PANEL,
            fg="#9fb3c8", font=("Segoe UI", 8), anchor="w",
        ).pack(fill="x", padx=16)
        self.combo_encoding = ttk.Combobox(
            panel_izquierdo, values=["Auto"] + data_processing.ENCODINGS_SOPORTADAS,
            state="readonly",
        )
        self.combo_encoding.set("Auto")
        self.combo_encoding.pack(padx=16, pady=(2, 8), fill="x")

        botones = [
            ("Abrir CSV", self.abrir_csv),
            ("Filtrado Exacto", self.abrir_filtrado_exacto),
            ("Filtrado por Rango", self.abrir_filtrado_rango),
            ("Limpieza de datos…", self.abrir_limpieza),
            ("Deshacer", self.deshacer),
            ("Restaurar original", self.restaurar_original),
            ("Guardar CSV", self.guardar_csv),
            ("Exportar a SQLite", self.exportar_sqlite),
            ("Reporte de Calidad", self.mostrar_reporte_calidad),
            ("Resetear", self.resetear_aplicacion),
        ]
        for texto, comando in botones:
            ttk.Button(
                panel_izquierdo, text=texto, command=comando, style="Accent.TButton"
            ).pack(pady=4, padx=16, fill="x")

        self.status_var = tk.StringVar(value="Sin datos cargados")
        tk.Label(
            panel_izquierdo, textvariable=self.status_var, bg=COLOR_PANEL,
            fg="#9fb3c8", font=("Segoe UI", 8), wraplength=190, justify="left",
        ).pack(side="bottom", pady=12, padx=12)

        panel_derecho = tk.Frame(self, bg=COLOR_FONDO)
        panel_derecho.pack(side="right", fill="both", expand=True, padx=10, pady=10)

        self.tree = ttk.Treeview(panel_derecho)
        self.tree.pack(side="left", fill="both", expand=True)

        scrollbar_y = ttk.Scrollbar(panel_derecho, orient="vertical", command=self.tree.yview)
        scrollbar_y.pack(side="right", fill="y")
        scrollbar_x = ttk.Scrollbar(panel_derecho, orient="horizontal", command=self.tree.xview)
        scrollbar_x.pack(side="bottom", fill="x")
        self.tree.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)

        self.tree.tag_configure("evenrow", background=COLOR_FILA_PAR)
        self.tree.tag_configure("oddrow", background=COLOR_FILA_IMPAR)

        # Columnas responsivas, al redimensionar ventanilla, recalculamos anchos
        self.tree.bind("<Configure>", self.ajustar_columnas)


    # Utilidades de estado e historial
    def _requiere_datos(self) -> bool:
        if self.df is None:
            messagebox.showwarning("Advertencia", "Primero debes abrir un archivo CSV.")
            return False
        return True

    def _actualizar_estado(self, detalle: str = ""):
        if self.df is None:
            self.status_var.set("Sin datos cargados")
            return
        texto = f"{len(self.df):,} filas x {len(self.df.columns)} columnas"
        if len(self.df) > MAX_FILAS_VISTA:
            texto += f" (tabla: primeras {MAX_FILAS_VISTA:,})"
        if detalle:
            texto += f"\n{detalle}"
        self.status_var.set(texto)

    def _aplicar_cambio(self, nuevo_df: pd.DataFrame, detalle: str):
        """Reemplaza el DataFrame actual guardando el anterior para poder deshacer."""
        self.historial.append(self.df)
        if len(self.historial) > MAX_HISTORIAL:
            self.historial.pop(0)
        self.df = nuevo_df
        self.mostrar_dataframe(nuevo_df)
        self._actualizar_estado(detalle)

    def deshacer(self):
        if not self.historial:
            messagebox.showinfo("Información", "No hay cambios que deshacer.")
            return
        self.df = self.historial.pop()
        self.mostrar_dataframe(self.df)
        self._actualizar_estado("último cambio deshecho")
        logger.info("Cambio deshecho. Pasos restantes: %d", len(self.historial))

    def restaurar_original(self):
        if self.df_original is None:
            messagebox.showwarning("Advertencia", "Primero debes abrir un archivo CSV.")
            return
        if self.df is self.df_original:
            messagebox.showinfo("Información", "Ya estás viendo los datos originales.")
            return
        self._aplicar_cambio(self.df_original, "datos originales restaurados")
        logger.info("Datos originales restaurados.")

    def _abrir_dialogo(self, titulo, campos, accion):
        """Crea una ventana de formulario.

        campos: lista de (clave, etiqueta, valores, inicial). valores=None crea
        un campo de texto; una lista crea una lista desplegable.
        accion(valores: dict) -> True cierra la ventana.
        Devuelve (ventana, widgets).
        """
        ventana = tk.Toplevel(self)
        ventana.title(titulo)
        ventana.configure(bg=COLOR_FONDO)
        ventana.transient(self)

        widgets = {}
        for fila, (clave, etiqueta, valores, inicial) in enumerate(campos):
            tk.Label(ventana, text=etiqueta, bg=COLOR_FONDO).grid(
                row=fila, column=0, padx=8, pady=5, sticky="e")
            if valores is None:
                widget = tk.Entry(ventana, width=30)
                if inicial:
                    widget.insert(0, inicial)
            else:
                widget = ttk.Combobox(ventana, values=valores, state="readonly", width=34)
                widget.set(inicial if inicial is not None else valores[0])
            widget.grid(row=fila, column=1, padx=8, pady=5)
            widgets[clave] = widget

        def aplicar():
            if accion({clave: w.get() for clave, w in widgets.items()}):
                ventana.destroy()

        ttk.Button(ventana, text="Aplicar", command=aplicar, style="Accent.TButton").grid(
            row=len(campos), columnspan=2, pady=10)
        return ventana, widgets

    # Carga y despliegue de datos
    def abrir_csv(self):
        ruta_archivo = filedialog.askopenfilename(
            filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")])
        if not ruta_archivo:
            return
        seleccion = self.combo_encoding.get()
        encoding = None if seleccion == "Auto" else seleccion
        try:
            logger.info("Intentando abrir: %s (codificación: %s)", ruta_archivo, seleccion)
            df, info = data_processing.leer_csv_con_info(ruta_archivo, encoding=encoding)
        except ValueError as e:
            logger.error("Error de lectura de CSV: %s", e)
            messagebox.showerror("Error", f"No se pudo abrir el archivo:\n{e}")
            return
        except Exception as e:
            logger.exception("Error inesperado al abrir el CSV.")
            messagebox.showerror("Error inesperado", str(e))
            return

        self.df = df
        self.df_original = df
        self.historial = []
        self.mostrar_dataframe(df)
        origen = "auto" if info["encoding_automatico"] else "manual"
        self._actualizar_estado(f"{info['encoding']} ({origen}), separador {info['separador']!r}")
        logger.info("DataFrame cargado. Shape=%s Columnas=%s", df.shape, list(df.columns))

    def mostrar_dataframe(self, df: pd.DataFrame):
        """Dibuja una vista previa (solo MAX_FILAS_VISTA filas) en la tabla preview."""
        self.tree.delete(*self.tree.get_children())

        columns = list(df.columns)
        self.tree["columns"] = columns
        self.tree["show"] = "headings"

        vista = df.head(MAX_FILAS_VISTA)
        vista_txt = vista.astype(object).where(vista.notna(), "")

        anchos_base = {}
        for col in columns:
            self.tree.heading(col, text=str(col))
            contenido_max = vista_txt[col].astype(str).str.len().max() if not vista.empty else 0
            ancho = max(len(str(col)) * 10, int(contenido_max) * 8)
            anchos_base[col] = min(max(ancho, 60), 260)

        total_base = sum(anchos_base.values()) or 1
        # Guardamos la proporción de cada columna para recalcular al redimensionar
        self.column_ratios = {col: ancho / total_base for col, ancho in anchos_base.items()}

        for col in columns:
            self.tree.column(col, anchor="w", width=anchos_base[col], stretch=True)

        for idx, fila in enumerate(vista_txt.itertuples(index=False, name=None)):
            tag = "evenrow" if idx % 2 == 0 else "oddrow"
            self.tree.insert("", "end", values=[str(v) for v in fila], tags=(tag,))

        logger.info("Mostrando %d de %d filas y %d columnas",
                    len(vista), len(df), len(df.columns))
        # Forzamos un primer ajuste de columnas una vez que el widget tiene tamaño real
        self.after(50, self.ajustar_columnas)

    def ajustar_columnas(self, event=None):
        """Redistribuye el ancho de las columnas del Treeview proporcionalmente
        al ancho disponible, manteniendo la responsividad."""
        columnas = self.tree["columns"]
        if not columnas or not self.column_ratios:
            return

        ancho_disponible = self.tree.winfo_width()
        if ancho_disponible <= 1:
            return

        for col in columnas:
            ratio = self.column_ratios.get(col, 1 / len(columnas))
            nuevo_ancho = max(int(ancho_disponible * ratio), 60)
            self.tree.column(col, width=nuevo_ancho)

    # Filtros
    def abrir_filtrado_exacto(self):
        if not self._requiere_datos():
            return

        def aplicar(v):
            col, val = v["columna"], v["valor"]
            if val == "":
                messagebox.showerror("Error", "Debes ingresar un valor.")
                return False
            try:
                filtrado = data_processing.filtrar_exacto(self.df, col, val)
            except ValueError as e:
                messagebox.showerror("Error", str(e))
                return False
            if filtrado.empty:
                messagebox.showinfo("Información", f"No hay filas donde '{col}' sea '{val}'.")
                return False
            self._aplicar_cambio(filtrado, f"filtro exacto: {col} = {val}")
            return True

        self._abrir_dialogo(
            "Filtrado Exacto",
            [("columna", "Columna:", [str(c) for c in self.df.columns], None),
             ("valor", "Valor:", None, "")],
            aplicar,
        )

    def abrir_filtrado_rango(self):
        if not self._requiere_datos():
            return

        def aplicar(v):
            col = v["columna"]
            if v["minimo"] == "" or v["maximo"] == "":
                messagebox.showerror("Error", "Debes ingresar ambos valores: mínimo y máximo.")
                return False
            if not pd.to_numeric(self.df[col], errors="coerce").notna().any():
                messagebox.showerror("Error", f"La columna '{col}' no contiene datos numéricos.")
                return False
            try:
                filtrado = data_processing.filtrar_rango(self.df, col, v["minimo"], v["maximo"])
            except ValueError as e:
                messagebox.showerror("Error", str(e))
                return False
            if filtrado.empty:
                messagebox.showinfo("Información", "No existen datos en ese rango.")
                return False
            self._aplicar_cambio(filtrado, f"filtro de rango: {col} [{v['minimo']}, {v['maximo']}]")
            return True

        ventana, widgets = self._abrir_dialogo(
            "Filtrado por Rango",
            [("columna", "Columna:", [str(c) for c in self.df.columns], None),
             ("minimo", "Mínimo:", None, ""),
             ("maximo", "Máximo:", None, "")],
            aplicar,
        )
        etiqueta_rango = tk.Label(ventana, text="", bg=COLOR_FONDO, fg="#4a5568")
        etiqueta_rango.grid(row=4, column=0, columnspan=2, pady=(0, 10))

        def mostrar_rango(event=None):
            serie = pd.to_numeric(self.df[widgets["columna"].get()], errors="coerce")
            if serie.notna().any():
                etiqueta_rango.config(
                    text=f"Rango disponible: {serie.min():,.10g} a {serie.max():,.10g}")
            else:
                etiqueta_rango.config(text="Esta columna no tiene valores numéricos.")

        widgets["columna"].bind("<<ComboboxSelected>>", mostrar_rango)
        mostrar_rango()

    # Limpieza
    def abrir_limpieza(self):
        if not self._requiere_datos():
            return
        ventana = tk.Toplevel(self)
        ventana.title("Limpieza de datos")
        ventana.configure(bg=COLOR_FONDO)
        ventana.transient(self)
        opciones = [
            ("Eliminar duplicados", self.limpiar_duplicados),
            ("Tratar valores nulos…", self.limpiar_nulos),
            ("Normalizar texto…", self.limpiar_texto),
            ("Convertir tipo de columna…", self.limpiar_tipo),
        ]
        for texto, comando in opciones:
            ttk.Button(ventana, text=texto, command=comando, style="Accent.TButton").pack(
                padx=20, pady=6, fill="x")
        ttk.Button(ventana, text="Cerrar", command=ventana.destroy).pack(padx=20, pady=(6, 14))

    def limpiar_duplicados(self):
        if not self._requiere_datos():
            return
        n = data_processing.contar_duplicados(self.df)
        if n == 0:
            messagebox.showinfo("Información", "No hay filas duplicadas exactas.")
            return
        if not messagebox.askyesno(
                "Eliminar duplicados",
                f"Se eliminarán {n:,} filas duplicadas exactas (se conserva la primera). ¿Continuar?"):
            return
        self._aplicar_cambio(data_processing.eliminar_duplicados(self.df),
                             f"{n:,} duplicados eliminados")

    def limpiar_nulos(self):
        if not self._requiere_datos():
            return

        def aplicar(v):
            columnas = None if v["columna"] == TODAS else [v["columna"]]
            estrategia = ESTRATEGIAS_NULOS_GUI[v["estrategia"]]
            objetivo = list(self.df.columns) if columnas is None else columnas
            nulos_antes = int(self.df[objetivo].isna().sum().sum())
            if nulos_antes == 0:
                messagebox.showinfo("Información", "No hay valores nulos en esa selección.")
                return False
            try:
                nuevo = data_processing.tratar_nulos(
                    self.df, estrategia, columnas=columnas, valor=v["valor"] or None)
            except ValueError as e:
                messagebox.showerror("Error", str(e))
                return False
            nulos_despues = int(nuevo[objetivo].isna().sum().sum())
            self._aplicar_cambio(nuevo, f"nulos: {nulos_antes:,} → {nulos_despues:,}")
            return True

        self._abrir_dialogo(
            "Tratar valores nulos",
            [("columna", "Columna:", [TODAS] + [str(c) for c in self.df.columns], TODAS),
             ("estrategia", "Estrategia:", list(ESTRATEGIAS_NULOS_GUI), None),
             ("valor", "Valor (si rellenas con uno):", None, "")],
            aplicar,
        )

    def limpiar_texto(self):
        if not self._requiere_datos():
            return

        def aplicar(v):
            columnas = None if v["columna"] == TODAS_TEXTO else [v["columna"]]
            try:
                nuevo = data_processing.normalizar_texto(
                    self.df, columnas=columnas, caso=CASOS_TEXTO_GUI[v["caso"]])
            except ValueError as e:
                messagebox.showerror("Error", str(e))
                return False
            self._aplicar_cambio(nuevo, "texto normalizado")
            return True

        self._abrir_dialogo(
            "Normalizar texto",
            [("columna", "Columna:", [TODAS_TEXTO] + [str(c) for c in self.df.columns], TODAS_TEXTO),
             ("caso", "Mayúsculas/minúsculas:", list(CASOS_TEXTO_GUI), None)],
            aplicar,
        )

    def limpiar_tipo(self):
        if not self._requiere_datos():
            return

        def aplicar(v):
            col = v["columna"]
            try:
                nuevo, fallidos = data_processing.convertir_tipo(
                    self.df, col, TIPOS_GUI[v["tipo"]], formato=v["formato"] or None)
            except ValueError as e:
                messagebox.showerror("Error", str(e))
                return False
            self._aplicar_cambio(nuevo, f"'{col}' convertida a {v['tipo'].lower()}")
            if fallidos:
                messagebox.showwarning(
                    "Conversión parcial",
                    f"{fallidos:,} valores no se pudieron convertir y quedaron vacíos.\n"
                    "Puedes usar Deshacer si no es lo que esperabas.")
            return True

        self._abrir_dialogo(
            "Convertir tipo de columna",
            [("columna", "Columna:", [str(c) for c in self.df.columns], None),
             ("tipo", "Convertir a:", list(TIPOS_GUI), None),
             ("formato", "Formato de fecha (opcional, ej. %d/%m/%Y):", None, "")],
            aplicar,
        )

    # ------------------------------------------------------------------ #
    # Exportar / resetear
    # ------------------------------------------------------------------ #
    def guardar_csv(self):
        if self.df is None or self.df.empty:
            messagebox.showwarning("Advertencia", "No hay datos para guardar.")
            return
        ruta = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not ruta:
            return
        try:
            # utf-8-sig: Excel en Windows muestra bien los acentos.
            self.df.to_csv(ruta, index=False, encoding="utf-8-sig")
            logger.info("Datos guardados en '%s' (%d filas)", ruta, len(self.df))
            messagebox.showinfo("Éxito", "Datos guardados correctamente.")
        except OSError as e:
            logger.error("Error de E/S al guardar el CSV: %s", e)
            messagebox.showerror("Error", f"No se pudo guardar el archivo:\n{e}")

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

        nombre_tabla = simpledialog.askstring(
            "Nombre de tabla",
            "Nombre de la tabla (letras, números y _):",
            initialvalue="datos_filtrados",
        )
        if not nombre_tabla:
            return

        if data_processing.tabla_existe(ruta, nombre_tabla):
            if not messagebox.askyesno(
                    "La tabla ya existe",
                    f"La tabla '{nombre_tabla}' ya existe en esa base de datos.\n"
                    "¿Quieres reemplazarla? Esta acción no se puede deshacer."):
                return

        try:
            data_processing.exportar_sqlite(self.df, ruta, nombre_tabla)
            messagebox.showinfo("Éxito", f"Datos exportados a '{ruta}' en la tabla '{nombre_tabla}'.")
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            logger.error("Error al exportar a SQLite: %s", e)

    def mostrar_reporte_calidad(self):
        """Muestra el reporte de calidad de datos en una ventana emergente."""
        if self.df is None or self.df.empty:
            messagebox.showwarning("Advertencia", "Primero debes abrir un archivo CSV.")
            return

        reporte = data_processing.reporte_calidad(self.df)
        duplicados = data_processing.contar_duplicados(self.df)

        ventana = tk.Toplevel(self)
        ventana.title("Reporte de calidad de datos")
        ventana.geometry("600x400")
        ventana.configure(bg="#edf2f7")

        ttk.Label(
            ventana,
            text=f"Resumen de calidad: {len(self.df):,} filas, {len(self.df.columns)} columnas",
            font=("Segoe UI", 11, "bold"),
            background="#edf2f7",
        ).pack(pady=(15, 10))

        frame_tabla = ttk.Frame(ventana)
        frame_tabla.pack(fill="both", expand=True, padx=15, pady=10)

        tree = ttk.Treeview(frame_tabla, show="headings")
        tree["columns"] = list(reporte.columns)

        anchos = {"columna": (150, "w"), "tipo": (120, "w"),
                  "nulos": (80, "e"), "porcentaje_nulos": (120, "e")}
        for col in reporte.columns:
            tree.heading(col, text=col)
            ancho, ancla = anchos.get(col, (100, "w"))
            tree.column(col, width=ancho, anchor=ancla)

        for fila in reporte.itertuples(index=False, name=None):
            tree.insert("", "end", values=list(fila))

        scrollbar_y = ttk.Scrollbar(frame_tabla, orient="vertical", command=tree.yview)
        scrollbar_y.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scrollbar_y.set)
        tree.pack(side="left", fill="both", expand=True)

        ttk.Label(
            ventana,
            text=f"Filas duplicadas exactas: {duplicados:,}",
            font=("Segoe UI", 9),
            background="#edf2f7",
            foreground="#718096",
        ).pack(pady=(0, 15))

        ttk.Button(ventana, text="Cerrar", command=ventana.destroy).pack(pady=10)

    def resetear_aplicacion(self):
        if self.df is not None and not messagebox.askyesno(
                "Resetear", "Se cerrará el archivo actual y se perderán los cambios. ¿Continuar?"):
            return
        self.df = None
        self.df_original = None
        self.historial = []
        self.column_ratios = {}
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = []
        self.status_var.set("Sin datos cargados")
        logger.info("Aplicación reiniciada por el usuario.")


if __name__ == "__main__":
    configurar_logging()
    app = VentanaPrincipal()
    app.mainloop()
