# CSVInsight

[![Tests](https://github.com/emilioni03/CSVInsight-Project/actions/workflows/tests.yml/badge.svg)](https://github.com/emilioni03/CSVInsight-Project/actions/workflows/tests.yml)

A lightweight desktop application (Python + Tkinter) for exploring, filtering and cleaning CSV files without writing a new pandas script every time. It wraps the **ingest → transform → export** workflow in a reusable GUI, with the data logic separated from the interface so it can be tested and reused as a library.

![CSVInsight main window with a loaded CSV](docs/01-principal.png)

## Problem it solves

Raw CSV files arrive with different encodings (Windows vs. macOS), different delimiters, duplicated rows, missing values and inconsistent text. CSVInsight reads them reliably, shows a data-quality summary, lets you filter and clean the data step by step (with undo), and exports the result to CSV or SQLite.

## Features

- **Robust CSV reading**: detects the encoding and delimiter from a sample of the file and reads the whole file once.
  - Encodings: `utf-8`, `utf-8-sig` (BOM), `cp1252`, `iso-8859-1`, `macroman`.
  - Delimiters: `,` `;` tab `|` — chosen by which one gives the most consistent column count (quote-aware). Single-column files are supported.
  - If auto-detection guesses wrong, pick the encoding manually in the **Codificación al abrir** selector and reopen the file.
- **Filtering**: exact match (numeric-aware: `1` matches `1.0`; nulls never match) and numeric range (shows the available min–max for the selected column).
- **Cleaning** (**Limpieza de datos…**): remove duplicates, handle nulls (drop rows / fill with a value, mean, median or mode), normalize text (trim, collapse spaces, title/upper/lower case) and convert column types (numeric, date with optional format, text). Values that cannot be converted are reported.
- **Undo / restore**: every change can be undone (last 10 steps) and the original file can be restored.
- **Data quality report**: type, null count and null percentage per column, plus the number of exact duplicate rows.
- **Export**: CSV (UTF-8 with BOM so Excel shows accents correctly) and SQLite (asks before replacing an existing table; table names are validated).
- **Interface language**: the GUI labels are in Spanish; the code, docs and README are in English.
- **Large files**: the table shows a preview of the first 1,000 rows; filters, cleaning and exports always work on the full data.
- **Logging**: every action is logged to the console and to `csvinsight.log`.
- **Responsive columns**: table columns resize proportionally with the window.

## Tech stack

- **Python 3.11+**
- **pandas** — data manipulation
- **Tkinter / ttk** — graphical interface
- **chardet** — last-resort encoding hint when no candidate encoding looks plausible
- **pytest** — unit tests

## Installation

```bash
git clone https://github.com/emilioni03/CSVInsight-Project.git
cd CSVInsight-Project
python3 -m pip install -r requirements.txt
```

## Usage

```bash
python3 app.py
```

1. **Abrir CSV** and select your file (leave the encoding on *Auto* unless the accents look wrong).
2. Use **Filtrado Exacto** / **Filtrado por Rango**, or **Limpieza de datos…** to clean.
3. **Deshacer** reverts the last change; **Restaurar original** goes back to the file as loaded.
4. **Reporte de Calidad** shows the data-quality summary.
5. **Guardar CSV** or **Exportar a SQLite** to save the result.
6. **Resetear** closes the current file.

## Screenshots

The examples below use a sample dataset of tortilla prices in Mexico (300,486 rows, 7 columns, 2.13% of prices missing).

**Data quality report** — type, null count and null percentage per column, plus exact duplicate rows:

![Data quality report](docs/02-reporte.png)

**Cleaning** — duplicates, null handling, text normalization and column type conversion (the status bar shows nulls going from 6,390 to 0 after dropping the rows with nulls):

![Data cleaning dialogs](docs/03-limpieza.png)

**Range filter** — the dialog shows the available min–max of the selected column (here, `Year` from 2010 to 2015, leaving 175,352 rows):

![Range filter dialog](docs/04-filtrar_rango.png)

**Export** — save the filtered result to CSV or SQLite:

![Export to SQLite](docs/05-exportacion.png)

## Testing

```bash
python3 -m pytest test_data_processing.py -v
```

The suite (58 tests) covers the data logic:

- **CSV reading**: each supported encoding (UTF-8, UTF-8 with BOM, cp1252, Latin-1, MacRoman), checking the decoded *content* and not only the row count; manual encoding selection; delimiter detection (`,` `;` tab `|`, quote-aware); and edge cases (empty file, header only, single column, missing file).
- **Filters**: exact match (numeric-aware, nulls never match), numeric range (boundaries and invalid input) and combined conditions; inputs are never modified.
- **Cleaning**: duplicates, every null-handling strategy, text normalization and type conversion (including values that cannot be converted).
- **Quality report** and **SQLite export** (replace vs. fail on an existing table, invalid table names, empty data).

The GUI is a thin layer over these functions and is not covered by automated tests.

## Project structure

```
CSVInsight-Project/
├── data_processing.py      # Data logic: reading, filters, cleaning, report, SQLite
├── app.py                  # GUI (Tkinter)
├── test_data_processing.py # Unit tests with pytest
├── requirements.txt
├── docs/                   # Screenshots used in this README
├── .github/workflows/      # CI: runs the tests on every push
└── README.md
```

## Example (as a library)

```python
import data_processing as fp

df, info = fp.leer_csv_con_info("sales_data.csv")      # info: encoding, separator, rows...
df = fp.eliminar_duplicados(df)
df = fp.normalizar_texto(df, columnas=["region"], caso="titulo")
df = fp.tratar_nulos(df, "rellenar_valor", columnas=["region"], valor="SIN_REGION")
df, fallidos = fp.convertir_tipo(df, "amount", "numerico")

filtered = fp.filtrar_exacto(df, "region", "North")
filtered = fp.filtrar_rango(filtered, "amount", 1000, 5000)

print(fp.reporte_calidad(filtered))
filtered.to_csv("filtered_sales.csv", index=False)
fp.exportar_sqlite(filtered, "output.db", "sales_filtered")
```

## Known limitations

- Encoding detection is a heuristic on a sample of the file. Single-byte encodings (`cp1252`, `iso-8859-1`, `macroman`) can only be told apart by how plausible the decoded text looks, so a file with very few accented characters can be misdetected — use the manual selector in that case.
- The whole file is loaded into memory (pandas); extremely large files may not be supported.
- Tests run in CI on Python 3.11, 3.12 and 3.13 with the latest pandas allowed by `requirements.txt`; `requirements.txt` allows pandas ≥ 2.0 but pandas 2.x was not tested.