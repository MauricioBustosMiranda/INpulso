"""Crear archivo temporal para stock-import-ui.cjs."""
import os
from pathlib import Path
from openpyxl import Workbook

workbook = Workbook()
sheet = workbook.active
sheet.append(["codigo", "nombre", "costo", "precio"])
sheet.append(["003333", "Excel QA", 100, 200])
sheet.append(["003333", "Duplicado", 100, 200])
workbook.save(Path(os.environ["TEMP"]) / "inpulso-prueba.xlsx")
