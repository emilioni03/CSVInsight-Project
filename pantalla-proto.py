"""
Interfaz gráfica (Tkinter) del proyecto "Filtro de Datos CSV".
Incluye logging, manejo de errores más específico, estética renovada
con ttk.Style y columnas del Treeview responsivas al tamaño de ventana.
"""

import logging
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
from PIL import Image, ImageTk, ImageSequence

import funcionesproto

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# Paleta de colores centralizada (fácil de retocar)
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


class VentanaPrincipal(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Filtro de Datos CSV")
        self.geometry("1050x620")
        self.minsize(760, 420)
        self.configure(bg=COLOR_FONDO)

        self.df: pd.DataFrame | None = None
        self.gif_frames = []
        self.gif_index = 0
        self.column_ratios: dict[str, float] = {}

        self.configurar_estilo()
        self.crear_widgets()

    # ------------------------------------------------------------------ #
    # Estilo y estética
    # ------------------------------------------------------------------ #
    def configurar_estilo(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            logger.warning("Tema 'clam' no disponible, usando el tema por defecto.")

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
        style.map(
            "Treeview.Heading",
            background=[("active", COLOR_ACENTO_HOVER)],
        )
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
            padding=8,
            borderwidth=0,
        )
        style.map(
            "Accent.TButton",
            background=[("active", COLOR_ACENTO_HOVER)],
        )

    # ------------------------------------------------------------------ #
    # Construcción de la interfaz
    # ------------------------------------------------------------------ #
    def crear_widgets(self):
        panel_izquierdo = tk.Frame(self, bg=COLOR_PANEL, width=220)
        panel_izquierdo.pack(side="left", fill="y")
        panel_izquierdo.pack_propagate(False)

        tk.Label(
            panel_izquierdo, text="Filtro CSV", bg=COLOR_PANEL, fg=COLOR_PANEL_TEXTO,
            font=("Segoe UI", 14, "bold"), pady=16,
        ).pack(fill="x")

        botones = [
            ("Abrir CSV", self.abrir_csv),
            ("Filtrado Exacto", self.abrir_filtrado_exacto),
            ("Filtrado por Rango", self.abrir_filtrado_rango),
            ("Guardar CSV", self.guardar_csv),
            ("Resetear", self.resetear_aplicacion),
        ]
        for texto, comando in botones:
            ttk.Button(
                panel_izquierdo, text=texto, command=comando, style="Accent.TButton"
            ).pack(pady=6, padx=16, fill="x")

        self.label_gif = tk.Label(panel_izquierdo, bg=COLOR_PANEL)
        self.label_gif.pack(pady=24)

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

        # Columnas responsivas: al redimensionar el Treeview, recalculamos anchos
        self.tree.bind("<Configure>", self.ajustar_columnas)

    # ------------------------------------------------------------------ #
    # Carga y despliegue de datos
    # ------------------------------------------------------------------ #
    def abrir_csv(self):
        ruta_archivo = filedialog.askopenfilename(filetypes=[("Archivos CSV", "*.csv")])
        if not ruta_archivo:
            return
        try:
            logger.info("Intentando abrir: %s", ruta_archivo)
            self.df = funcionesproto.leer_csv(ruta_archivo)
            logger.info("DataFrame cargado. Shape=%s Columnas=%s", self.df.shape, list(self.df.columns))
            self.mostrar_dataframe(self.df)
            self.status_var.set(f"{len(self.df)} filas x {len(self.df.columns)} columnas")
        except ValueError as e:
            logger.error("Error de lectura de CSV: %s", e)
            messagebox.showerror("Error", f"No se pudo abrir el archivo:\n{e}")
        except Exception as e:
            logger.exception("Error inesperado al abrir el CSV.")
            messagebox.showerror("Error inesperado", str(e))

    def mostrar_dataframe(self, df: pd.DataFrame):
        self.tree.delete(*self.tree.get_children())

        columns = list(df.columns)
        self.tree["columns"] = columns
        self.tree["show"] = "headings"

        anchos_base = {}
        for col in columns:
            self.tree.heading(col, text=str(col))
            contenido_max = df[col].astype(str).str.len().max() if not df.empty else 0
            ancho = max(len(str(col)) * 10, int(contenido_max) * 8)
            anchos_base[col] = min(max(ancho, 60), 260)

        total_base = sum(anchos_base.values()) or 1
        # Guardamos la proporción de cada columna para recalcular al redimensionar
        self.column_ratios = {col: ancho / total_base for col, ancho in anchos_base.items()}

        for col in columns:
            self.tree.column(col, anchor="w", width=anchos_base[col], stretch=True)

        for idx, (_, row) in enumerate(df.iterrows()):
            values = ["" if pd.isna(val) else str(val) for val in row]
            tag = "evenrow" if idx % 2 == 0 else "oddrow"
            self.tree.insert("", "end", values=values, tags=(tag,))

        logger.info("Mostrando %d filas y %d columnas", len(df), len(df.columns))
        # Forzamos un primer ajuste de columnas una vez que el widget tiene tamaño real
        self.after(50, self.ajustar_columnas)

    def ajustar_columnas(self, event=None):
        """Redistribuye el ancho de las columnas del Treeview proporcionalmente
        al ancho disponible, manteniendo la proporción relativa original."""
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

    # ------------------------------------------------------------------ #
    # Filtros
    # ------------------------------------------------------------------ #
    def abrir_filtrado_exacto(self):
        if self.df is None:
            messagebox.showwarning("Advertencia", "Primero debes abrir un archivo CSV.")
            return

        ventana = tk.Toplevel(self)
        ventana.title("Filtrado Exacto")
        ventana.configure(bg=COLOR_FONDO)

        tk.Label(ventana, text="Columna:", bg=COLOR_FONDO).grid(row=0, column=0, padx=5, pady=5)
        columna_entry = ttk.Combobox(ventana, values=list(self.df.columns))
        columna_entry.grid(row=0, column=1, padx=5, pady=5)

        tk.Label(ventana, text="Valor:", bg=COLOR_FONDO).grid(row=1, column=0, padx=5, pady=5)
        valor_entry = tk.Entry(ventana)
        valor_entry.grid(row=1, column=1, padx=5, pady=5)

        def aplicar_filtro():
            col = columna_entry.get()
            val = valor_entry.get()

            if col == "":
                messagebox.showerror("Error", "Debes seleccionar una columna.")
                return
            if val == "":
                messagebox.showerror("Error", "Debes ingresar un valor.")
                return
            if val not in self.df[col].astype(str).values:
                messagebox.showerror("Error", f"El valor '{val}' no existe en la columna '{col}'.")
                return

            try:
                filtrado = funcionesproto.filtrar_exacto(self.df, col, val)
                self.df = filtrado
                self.mostrar_dataframe(filtrado)
                self.status_var.set(f"{len(filtrado)} filas x {len(filtrado.columns)} columnas (filtrado)")
                ventana.destroy()
            except ValueError as e:
                messagebox.showerror("Error", str(e))

        ttk.Button(ventana, text="Filtrar", command=aplicar_filtro, style="Accent.TButton").grid(
            row=2, columnspan=2, pady=10
        )

    def abrir_filtrado_rango(self):
        if self.df is None:
            messagebox.showwarning("Advertencia", "Primero debes abrir un archivo CSV.")
            return

        ventana = tk.Toplevel(self)
        ventana.title("Filtrado por Rango")
        ventana.configure(bg=COLOR_FONDO)

        tk.Label(ventana, text="Columna:", bg=COLOR_FONDO).grid(row=0, column=0, padx=5, pady=5)
        columna_entry = ttk.Combobox(ventana, values=list(self.df.columns))
        columna_entry.grid(row=0, column=1, padx=5, pady=5)

        tk.Label(ventana, text="Mínimo:", bg=COLOR_FONDO).grid(row=1, column=0, padx=5, pady=5)
        min_entry = tk.Entry(ventana)
        min_entry.grid(row=1, column=1, padx=5, pady=5)

        tk.Label(ventana, text="Máximo:", bg=COLOR_FONDO).grid(row=2, column=0, padx=5, pady=5)
        max_entry = tk.Entry(ventana)
        max_entry.grid(row=2, column=1, padx=5, pady=5)

        def aplicar_filtro():
            col = columna_entry.get()
            min_val = min_entry.get()
            max_val = max_entry.get()

            if col == "":
                messagebox.showerror("Error", "Debes seleccionar una columna.")
                return
            if min_val == "" or max_val == "":
                messagebox.showerror("Error", "Debes ingresar ambos valores: mínimo y máximo.")
                return

            try:
                min_num = float(min_val)
                max_num = float(max_val)
            except ValueError:
                messagebox.showerror("Error", "Los valores mínimo y máximo deben ser numéricos.")
                return

            if min_num > max_num:
                messagebox.showerror("Error", "El valor mínimo no puede ser mayor que el máximo.")
                return

            if not pd.api.types.is_numeric_dtype(self.df[col]):
                messagebox.showerror("Error", f"La columna '{col}' no contiene datos numéricos.")
                return

            try:
                filtrado = funcionesproto.filtrar_rango(self.df, col, min_num, max_num)
                if filtrado.empty:
                    messagebox.showinfo("Información", "No existen datos en ese rango.")
                    return
                self.df = filtrado
                self.mostrar_dataframe(filtrado)
                self.status_var.set(f"{len(filtrado)} filas x {len(filtrado.columns)} columnas (filtrado)")
                ventana.destroy()
            except ValueError as e:
                messagebox.showerror("Error", str(e))

        ttk.Button(ventana, text="Filtrar", command=aplicar_filtro, style="Accent.TButton").grid(
            row=3, columnspan=2, pady=10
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
            self.df.to_csv(ruta, index=False)
            logger.info("Datos guardados en '%s'", ruta)
            messagebox.showinfo("Éxito", "Datos guardados correctamente.")
        except OSError as e:
            logger.error("Error de E/S al guardar el CSV: %s", e)
            messagebox.showerror("Error", f"No se pudo guardar el archivo:\n{e}")

    def resetear_aplicacion(self):
        self.df = None
        self.column_ratios = {}
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = []
        self.status_var.set("Sin datos cargados")
        logger.info("Aplicación reiniciada por el usuario.")
        messagebox.showinfo("Reinicio", "Aplicación reiniciada.")


if __name__ == "__main__":
    app = VentanaPrincipal()
    app.mainloop()