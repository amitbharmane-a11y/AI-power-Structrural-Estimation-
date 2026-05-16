from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(bold=True, color="FFFFFF")
TOTAL_FONT = Font(bold=True)


def _autosize_columns(ws):

    for col in ws.columns:

        letter = get_column_letter(col[0].column)
        width = max(len(str(c.value or "")) for c in col) + 2
        ws.column_dimensions[letter].width = min(width, 48)


def _write_table(ws, headers, rows, start_row=1):

    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=start_row, column=c, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT

    for r, row in enumerate(rows, start_row + 1):

        for c, h in enumerate(headers, 1):
            ws.cell(row=r, column=c, value=row.get(h, ""))

    _autosize_columns(ws)


def _category_totals(rows):

    totals = defaultdict(float)

    for row in rows:

        cat = row.get("Category", "Other")
        unit = row.get("Unit", "")
        qty = row.get("Quantity", 0)

        try:
            qty = float(qty)
        except (TypeError, ValueError):
            qty = 0.0

        key = f"{cat} ({unit})" if unit else cat
        totals[key] += qty

    return totals


def export_to_excel(boq_data, output_path=None):

    if output_path is None:
        output_path = "uploads/BOQ.xlsx"

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    headers = [
        "Category",
        "ID",
        "Description",
        "Count",
        "Dimensions",
        "Unit",
        "Quantity",
        "Notes",
    ]

    if "Drawing" in (boq_data[0] if boq_data else {}):
        headers.insert(0, "Drawing")

    if "Sheet" in (boq_data[0] if boq_data else {}):
        idx = 1 if "Drawing" in headers else 0
        headers.insert(idx, "Sheet")

    wb = Workbook()

    ws_detail = wb.active
    ws_detail.title = "BOQ Detail"
    _write_table(ws_detail, headers, boq_data)

    totals = _category_totals(boq_data)

    ws_summary = wb.create_sheet("BOQ Summary")
    sum_headers = ["Category (Unit)", "Total Quantity"]
    sum_rows = [
        {"Category (Unit)": k, "Total Quantity": round(v, 4)}
        for k, v in sorted(totals.items())
    ]
    _write_table(ws_summary, sum_headers, sum_rows)

    grand = sum(
        v for k, v in totals.items()
        if "m3" in k.lower() or "m2" in k.lower() or "kg" in k.lower()
    )

    total_row = len(sum_rows) + 3
    ws_summary.cell(row=total_row, column=1, value="BOQ Total Calculation").font = TOTAL_FONT
    ws_summary.cell(row=total_row, column=2, value=round(grand, 4)).font = TOTAL_FONT

    wb.save(output_path)

    return output_path
