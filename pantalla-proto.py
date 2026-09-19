import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import funcionesproto


class VentanaPrincipal(tk.Tk):
    def __init__(self):
        super().__init__()

        # Configuración básica de la ventana
        self.title("CSVInsight Program")
        self.geometry("1000x600")
        self.minsize(900, 500)
        self.configure(bg="#edf2f7")  # gris-azul muy claro

        # Estado de la aplicación
        self.df = None
        self.sidebar_visible = True  # estado del menú lateral

        # Fuentes base
        self.fuente_principal = ("Segoe UI", 10)
        self.fuente_titulo = ("Segoe UI", 18, "bold")

        # Estilos ttk centralizados
        self.configurar_estilos()

        # Construcción de la interfaz
        self.crear_layout()

    def configurar_estilos(self):
        """Configura los estilos visuales de ttk para la aplicación."""
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        # Colores base
        color_fondo = "#edf2f7"
        color_sidebar = "#2b3a67"
        color_header = "#1a202c"
        color_acento = "#4299e1"
        color_texto_claro = "#f7fafc"

        # Frames
        style.configure("Header.TFrame", background=color_header)
        style.configure("Sidebar.TFrame", background=color_sidebar)
        style.configure("Content.TFrame", background=color_fondo)

        # Labels
        style.configure(
            "Header.TLabel",
            background=color_header,
            foreground=color_texto_claro,
            font=("Segoe UI", 18, "bold"),
        )
        style.configure(
            "Sidebar.TLabel",
            background=color_sidebar,
            foreground=color_texto_claro,
            font=("Segoe UI", 10),
        )

        # Botones principales (sidebar)
        style.configure(
            "Sidebar.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=8,
            foreground=color_texto_claro,
            background=color_sidebar,
            borderwidth=0,
        )
        style.map(
            "Sidebar.TButton",
            background=[("active", color_acento)],
            foreground=[("active", "#ffffff")],
        )

        # Treeview (tabla)
        style.configure(
            "Custom.Treeview",
            background=color_fondo,
            fieldbackground=color_fondo,
            foreground="#1a202c",
            rowheight=24,
            bordercolor="#cbd5e0",
            borderwidth=1,
            font=("Segoe UI", 9),
        )
        style.map(
            "Custom.Treeview",
            background=[("selected", "#bee3f8")],
            foreground=[("selected", "#1a202c")],
        )
        style.configure(
            "Custom.Treeview.Heading",
            background=color_acento,
            foreground="#ffffff",
            font=("Segoe UI", 10, "bold"),
        )

    def crear_layout(self):
        """Crea el layout general: encabezado, sidebar y contenido."""
        # Marco principal
        main_frame = ttk.Frame(self, style="Content.TFrame")
        main_frame.pack(fill="both", expand=True)

        # Encabezado superior
        header = ttk.Frame(main_frame, style="Header.TFrame", height=50)
        header.pack(side="top", fill="x")

        # Botón para mostrar/ocultar menú lateral
        btn_menu = ttk.Button(
            header,
            text="☰ Menú",
            command=self.toggle_sidebar,
        )
        btn_menu.pack(side="left", padx=10, pady=8)

        titulo = ttk.Label(
            header,
            text="CSVInsight",
            style="Header.TLabel",
            anchor="center",
        )
        titulo.pack(fill="both", pady=8)

        # Contenedor central (sidebar + contenido)
        center = ttk.Frame(main_frame, style="Content.TFrame")
        center.pack(side="top", fill="both", expand=True)

        # Sidebar
        self.sidebar = ttk.Frame(center, style="Sidebar.TFrame", width=220)
        self.sidebar.pack(side="left", fill="y")

        # Frame interno para centrar título + botones
        buttons_frame = ttk.Frame(self.sidebar, style="Sidebar.TFrame")
        buttons_frame.pack(fill="y", expand=True)

        ttk.Button(
            buttons_frame,
            text="Abrir CSV",
            style="Sidebar.TButton",
            command=self.abrir_csv,
        ).pack(fill="x", padx=25, pady=8)

        ttk.Button(
            buttons_frame,
            text="Filtrado Exacto",
            style="Sidebar.TButton",
            command=self.abrir_filtrado_exacto,
        ).pack(fill="x", padx=25, pady=8)

        ttk.Button(
            buttons_frame,
            text="Filtrado por Rango",
            style="Sidebar.TButton",
            command=self.abrir_filtrado_rango,
        ).pack(fill="x", padx=25, pady=8)

        ttk.Button(
            buttons_frame,
            text="Guardar CSV",
            style="Sidebar.TButton",
            command=self.guardar_csv,
        ).pack(fill="x", padx=25, pady=8)

        ttk.Button(
            buttons_frame,
            text="Resetear",
            style="Sidebar.TButton",
            command=self.resetear_aplicacion,
        ).pack(fill="x", padx=25, pady=8)

        ttk.Button(
            buttons_frame,
            text="Ayuda",
            style="Sidebar.TButton",
            command=self.mostrar_ayuda,
        ).pack(fill="x", padx=25, pady=8)

        # Área de contenido (tabla)
        self.content_frame = ttk.Frame(center, style="Content.TFrame")
        self.content_frame.pack(side="right", fill="both", expand=True)

        etiqueta_tabla = ttk.Label(
            self.content_frame,
            text="Datos cargados",
            font=("Segoe UI", 11, "bold"),
            background="#edf2f7",
            foreground="#2d3748",
        )
        etiqueta_tabla.pack(anchor="w", padx=15, pady=(15, 0))

        # Contenedor de la tabla con grid para scrollbars fijos
        table_container = ttk.Frame(self.content_frame, style="Content.TFrame")
        table_container.pack(fill="both", expand=True, padx=15, pady=10)

        table_container.rowconfigure(0, weight=1)
        table_container.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            table_container,
            style="Custom.Treeview",
            show="headings",
        )
        self.tree.grid(row=0, column=0, sticky="nsew")

        # Scrollbar vertical
        self.scrollbar_y = ttk.Scrollbar(
            table_container,
            orient="vertical",
            command=self.tree.yview,
        )
        self.scrollbar_y.grid(row=0, column=1, sticky="ns")

        # Scrollbar horizontal
        self.scrollbar_x = ttk.Scrollbar(
            table_container,
            orient="horizontal",
            command=self.tree.xview,
        )
        self.scrollbar_x.grid(row=1, column=0, sticky="ew")

        self.tree.configure(
            yscrollcommand=self.scrollbar_y.set,
            xscrollcommand=self.scrollbar_x.set,
        )
        # Ajustar columnas automáticamente cuando cambie el tamaño del área de contenido
        self.content_frame.bind("<Configure>", self.ajustar_columnas)


    # ---------------- LÓGICA DE NEGOCIO ----------------

    def abrir_csv(self):
        """Abre un archivo CSV y lo muestra en el Treeview."""
        ruta_archivo = filedialog.askopenfilename(
            filetypes=[("Archivos CSV", "*.csv")]
        )
        if ruta_archivo:
            try:
                self.df = funcionesproto.leer_csv(ruta_archivo)
                self.mostrar_dataframe(self.df)
            except Exception as e:
                messagebox.showerror(
                    "Error",
                    f"No se pudo abrir el archivo:\n{e}",
                )

    def mostrar_dataframe(self, df: pd.DataFrame):
        """Muestra un DataFrame en el Treeview principal (limitando filas visibles)."""
        # Limpiar contenido previo
        self.tree.delete(*self.tree.get_children())

        # Configurar columnas
        columnas = list(df.columns)
        self.tree["columns"] = columnas

        for col in columnas:
            self.tree.heading(col, text=col, anchor="w")
            # El ancho final lo controlará el layout / barras de scroll
            self.tree.column(col, anchor="w", width=120, stretch=True)

        # Limitar el número de filas visibles para mejorar rendimiento
        max_filas = 5000  # puedes cambiar este número si lo deseas
        df_vista = df.head(max_filas)

        # Insertar solo las primeras N filas
        for _, row in df_vista.iterrows():
            self.tree.insert("", "end", values=list(row))

        # Mostrar mensaje si hay más filas que las visibles
        if len(df) > max_filas:
            messagebox.showinfo(
                "Información",
                f"Se muestran solo las primeras {max_filas} filas de {len(df)} en total."
            )


    def ajustar_columnas(self, event=None):
        """
        Ajusta el ancho de las columnas del Treeview para que usen el
        espacio disponible en el área de contenido.

        Si hay muchas columnas, se respeta un ancho mínimo y se usa
        la barra de desplazamiento horizontal.
        """
        if self.df is None or self.df.empty:
            return

        columnas = list(self.df.columns)
        if not columnas:
            return

        # Ancho disponible dentro del frame de contenido
        if event is not None:
            ancho_disponible = max(event.width - 60, 200)
        else:
            # Fallback si no viene evento (por ejemplo, primera carga)
            self.update_idletasks()
            ancho_disponible = max(self.content_frame.winfo_width() - 60, 200)

        # Ancho base por columna (mínimo 80px)
        ancho_columna = max(80, ancho_disponible // len(columnas))

        for col in columnas:
            # stretch=False para que el ancho lo controlemos nosotros
            self.tree.column(col, width=ancho_columna, stretch=False)

    def abrir_filtrado_exacto(self):
        """Abre una ventana para aplicar un filtrado exacto."""
        if self.df is None:
            messagebox.showwarning(
                "Advertencia",
                "Primero debes abrir un archivo CSV.",
            )
            return

        ventana = tk.Toplevel(self)
        ventana.title("Filtrado Exacto")
        ventana.configure(bg="#edf2f7")

        tk.Label(ventana, text="Columna:", bg="#edf2f7").grid(
            row=0, column=0, padx=5, pady=5, sticky="e"
        )
        columna_entry = ttk.Combobox(
            ventana,
            values=list(self.df.columns),
            state="readonly",
        )
        columna_entry.grid(row=0, column=1, padx=5, pady=5)

        tk.Label(ventana, text="Valor:", bg="#edf2f7").grid(
            row=1, column=0, padx=5, pady=5, sticky="e"
        )
        valor_entry = tk.Entry(ventana)
        valor_entry.grid(row=1, column=1, padx=5, pady=5)

        def aplicar_filtro():
            col = columna_entry.get()
            val = valor_entry.get()

            if col == "":
                messagebox.showerror(
                    "Error",
                    "Debes seleccionar una columna.",
                )
                return

            if val == "":
                messagebox.showerror(
                    "Error",
                    "Debes ingresar un valor.",
                )
                return

            if val not in self.df[col].astype(str).values:
                messagebox.showerror(
                    "Error",
                    f"El valor '{val}' no existe en la columna '{col}'.",
                )
                return

            try:
                filtrado = funcionesproto.filtrar_exacto(self.df, col, val)
                self.df = filtrado
                self.mostrar_dataframe(filtrado)
                ventana.destroy()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        ttk.Button(
            ventana,
            text="Filtrar",
            command=aplicar_filtro,
        ).grid(row=2, columnspan=2, pady=10)

    def abrir_filtrado_rango(self):
        """Abre una ventana para aplicar un filtrado por rango numérico."""
        if self.df is None:
            messagebox.showwarning(
                "Advertencia",
                "Primero debes abrir un archivo CSV.",
            )
            return

        ventana = tk.Toplevel(self)
        ventana.title("Filtrado por Rango")
        ventana.configure(bg="#edf2f7")

        tk.Label(ventana, text="Columna:", bg="#edf2f7").grid(
            row=0, column=0, padx=5, pady=5, sticky="e"
        )
        columna_entry = ttk.Combobox(
            ventana,
            values=list(self.df.columns),
            state="readonly",
        )
        columna_entry.grid(row=0, column=1, padx=5, pady=5)

        # Label para mostrar rango disponible
        label_rango = tk.Label(
            ventana, 
            text="Selecciona una columna para ver el rango disponible",
            bg="#edf2f7",
            fg="#4299e1",
            font=("Segoe UI", 9)
        )
        label_rango.grid(row=1, column=0, columnspan=2, pady=5)

        # Función que se ejecuta cuando se selecciona una columna
        def mostrar_rango_disponible(event):
            col = columna_entry.get()
            if col and col in self.df.columns:
                try:
                    # Intentar convertir a numérico
                    serie_num = pd.to_numeric(self.df[col], errors='coerce')
                    
                    # Excluir valores NaN para el cálculo
                    serie_valida = serie_num.dropna()
                    
                    if len(serie_valida) == 0:
                        label_rango.config(
                            text="⚠️ Esta columna no contiene valores numéricos válidos",
                            fg="#e53e3e"
                        )
                    else:
                        min_val = serie_valida.min()
                        max_val = serie_valida.max()
                        
                        # Formatear según si son enteros o decimales
                        if pd.api.types.is_integer_dtype(serie_valida):
                            texto = f"Rango disponible: {int(min_val)} - {int(max_val)}"
                        else:
                            texto = f"Rango disponible: {min_val:.2f} - {max_val:.2f}"
                        
                        label_rango.config(text=texto, fg="#38a169")
                except Exception as e:
                    label_rango.config(
                        text=f"⚠️ Error al analizar columna: {str(e)}",
                        fg="#e53e3e"
                    )

        # Vincular la función al evento de selección
        columna_entry.bind("<<ComboboxSelected>>", mostrar_rango_disponible)

        tk.Label(ventana, text="Mínimo:", bg="#edf2f7").grid(
            row=2, column=0, padx=5, pady=5, sticky="e"
        )
        min_entry = tk.Entry(ventana)
        min_entry.grid(row=2, column=1, padx=5, pady=5)

        tk.Label(ventana, text="Máximo:", bg="#edf2f7").grid(
            row=3, column=0, padx=5, pady=5, sticky="e"
        )
        max_entry = tk.Entry(ventana)
        max_entry.grid(row=3, column=1, padx=5, pady=5)

        def aplicar_filtro():
            col = columna_entry.get()
            min_val = min_entry.get()
            max_val = max_entry.get()

            if col == "":
                messagebox.showerror(
                    "Error",
                    "Debes seleccionar una columna.",
                )
                return

            if min_val == "" or max_val == "":
                messagebox.showerror(
                    "Error",
                    "Debes ingresar ambos valores: mínimo y máximo.",
                )
                return

            try:
                min_num = float(min_val)
                max_num = float(max_val)
            except ValueError:
                messagebox.showerror(
                    "Error",
                    "Los valores mínimo y máximo deben ser numéricos.",
                )
                return

            if min_num > max_num:
                messagebox.showerror(
                    "Error",
                    "El valor mínimo no puede ser mayor que el máximo.",
                )
                return

            if not pd.api.types.is_numeric_dtype(self.df[col]):
                messagebox.showerror(
                    "Error",
                    f"La columna '{col}' no contiene datos numéricos.",
                )
                return

            try:
                # Aplicar filtro
                filtrado = funcionesproto.filtrar_rango(
                    self.df,
                    col,
                    min_num,
                    max_num,
                )
                
                if filtrado.empty:
                    messagebox.showinfo(
                        "Información",
                        "No existen datos en ese rango.",
                    )
                    return

                self.df = filtrado
                self.mostrar_dataframe(filtrado)
                ventana.destroy()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        ttk.Button(
            ventana,
            text="Filtrar",
            command=aplicar_filtro,
        ).grid(row=4, columnspan=2, pady=10)

    def guardar_csv(self):
        """Guarda el DataFrame actual en un archivo CSV."""
        if self.df is None or self.df.empty:
            messagebox.showwarning(
                "Advertencia",
                "No hay datos para guardar.",
            )
            return

        ruta = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
        )
        if ruta:
            try:
                self.df.to_csv(ruta, index=False)
                messagebox.showinfo(
                    "Éxito",
                    "Datos guardados correctamente.",
                )
            except Exception as e:
                messagebox.showerror(
                    "Error",
                    f"No se pudo guardar el archivo:\n{e}",
                )

    def toggle_sidebar(self):
        """Muestra u oculta el sidebar."""
        if self.sidebar_visible:
            # Ocultar sidebar
            self.sidebar.pack_forget()
            self.sidebar_visible = False
        else:
            # Volver a mostrar sidebar SIEMPRE antes del área de contenido
            self.sidebar.pack(side="left", fill="y", before=self.content_frame)
            self.sidebar_visible = True

    def resetear_aplicacion(self):
        """Reinicia el estado de la aplicación y limpia la tabla."""
        self.df = None
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = []
        messagebox.showinfo("Reinicio", "Aplicación reiniciada.")

    def mostrar_ayuda(self):
        """Contenido de Boton para Facil Acceso de Problemas Comunes """
        mensaje = (
            "Guía rápida de uso:\n\n"
            "1) Abrir CSV:\n"
            "   - Haz clic en 'Abrir CSV' y selecciona un archivo .csv.\n"
            "   - Si aparece un error, revisa que el archivo no esté vacío y tenga formato válido.\n\n"
            "2) Revisar datos:\n"
            "   - Verifica en la tabla que las columnas y filas se vean correctamente.\n"
            "   - Usa las barras de desplazamiento para recorrer todas las columnas y filas.\n\n"
            "3) Filtrado Exacto:\n"
            "   - Haz clic en 'Filtrado Exacto'.\n"
            "   - Elige una columna de la lista desplegable.\n"
            "   - Escribe el valor exacto que deseas buscar.\n"
            "   - Si aparece un mensaje de error, asegúrate de que el valor exista en la columna.\n\n"
            "4) Filtrado por Rango:\n"
            "   - Haz clic en 'Filtrado por Rango'.\n"
            "   - Selecciona una columna numérica.\n"
            "   - Ingresa los valores mínimo y máximo (solo números).\n"
            "   - Si ves un error de tipo de dato, revisa que la columna tenga números y no texto.\n\n"
            "5) Guardar resultado:\n"
            "   - Cuando estés conforme con el filtrado, haz clic en 'Guardar CSV'.\n"
            "   - Elige una ubicación y un nombre de archivo para guardar los datos filtrados.\n\n"
            "6) Problemas frecuentes:\n"
            "   - 'Primero debes abrir un archivo CSV': abre un archivo antes de intentar filtrar.\n"
            "   - 'La columna no contiene datos numéricos': elige otra columna o revisa tu archivo.\n"
            "   - 'No hay datos para guardar': aplica un filtro que devuelva filas o resetea y vuelve a cargar.\n"
        )

        messagebox.showinfo("Ayuda - Filtro de Datos CSV", mensaje)


if __name__ == "__main__":
    app = VentanaPrincipal()
    app.mainloop()