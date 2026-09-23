# CSVInsight

A lightweight desktop application for exploring, filtering, and cleaning CSV files without relying on Excel or ad-hoc scripts. Built with Python and Tkinter, CSVInsight wraps the repetitive workflow of **ingest → transform → export** into a reusable GUI tool with robust multi-encoding file reading.

## Problem it solves

Exploring a large CSV, filtering rows by exact match or numeric range, and exporting the result typically requires writing a new pandas script every time. CSVInsight wraps that workflow into a reusable interface with robust file reading that handles files from different operating systems and encodings.

## Features

- **Robust CSV reading**: Automatically tests 5 encodings (`utf-8`, `utf-8-sig`, `iso-8859-1`, `windows-1252`, `macroman`) and 4 delimiters (`,`, `;`, tab, `|`), with automatic detection as fallback. Solves common issues with files exported from macOS or Windows with different encodings.
- **Exact filtering**: Filter rows where a column exactly matches a specified value.
- **Range filtering**: Filter numeric columns within a min-max range, showing the available range before applying the filter.
- **Responsive columns**: Table columns adjust their width proportionally to their content when resizing the window.
- **Data quality report**: Generates a summary of data types, null counts, and null percentages per column.
- **Export**: Save filtered results as a new CSV file.
- **Logging**: Records every action (load, filters, save, errors) for debugging and traceability.

## Tech stack

- **Python 3.10+**
- **pandas** — data manipulation and filtering
- **Tkinter / ttk** — graphical user interface
- **chardet** — file encoding detection
- **pytest** — unit testing

## Installation

```bash
git clone https://github.com/emilioni03/CSVInsight-Project.git
cd CSVInsight-Project
python3 -m pip install -r requirements.txt
```

## Usage

```bash
python3 pantalla-proto.py
```

1. Click **Open CSV** and select your file.
2. Use **Exact Filter** or **Range Filter** to narrow down the data.
3. Click **Save CSV** to export the filtered result.
4. Use **Reset** to clear the view and load a new file.

## Testing

```bash
python3 -m pytest test_funcionesproto.py -v
```

## Project structure

```
CSVInsight-Project/
├── funcionesproto.py       # Data reading, filtering, and quality logic
├── pantalla-proto.py       # GUI (Tkinter)
├── test_funcionesproto.py  # Unit tests with pytest
├── requirements.txt
└── README.md
```

## Example

```python
import pandas as pd
import funcionesproto as fp

# Load CSV
df = fp.leer_csv("sales_data.csv")

# Apply exact filter
filtered = fp.filtrar_exacto(df, "region", "North")

# Apply range filter
filtered = fp.filtrar_rango(filtered, "amount", 1000, 5000)

# Generate quality report
report = fp.reporte_calidad(filtered)
print(report)

# Export to CSV
filtered.to_csv("filtered_sales.csv", index=False)

# Export to SQLite (optional)
fp.exportar_sqlite(filtered, "output.db", "sales_filtered")
```