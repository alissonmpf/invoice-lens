"""The Excel file: one sheet of invoices and one of items."""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from .i18n import translate

ISSUES = {
    "duplicate": "Possible duplicate",
    "price_jump": "Unusual price",
    "item_math": "Quantity times price differs from the item total",
    "products_sum": "Items do not add up",
    "total_mismatch": "Total does not match its parts",
    "bad_key": "Invalid access key",
    "not_authorized": "Authorization not found",
    "test_environment": "Test environment, no fiscal value",
    "return": "Return invoice",
}

MONEY, QUANTITY, DAY = "#,##0.00", "#,##0.####", "dd/mm/yyyy"
TAXES = [("ICMS", "icms", MONEY, 12), ("IPI", "ipi", MONEY, 12), ("PIS", "pis", MONEY, 12),
         ("COFINS", "cofins", MONEY, 12), ("IBS", "ibs", MONEY, 12), ("CBS", "cbs", MONEY, 12)]  # fmt: skip
INVOICES = [
    ("Issued on", "issued_on", DAY, 12),
    ("Number", "number", None, 10),
    ("Supplier", "supplier_name", None, 36),
    ("Tax id", "supplier_tax_id", None, 18),
    ("Products", "products", MONEY, 14),
    ("Discount", "discount", MONEY, 12),
    ("Freight", "freight", MONEY, 12),
    ("Other costs", "other", MONEY, 14),
    ("ICMS-ST", "icms_st", MONEY, 12),
    *TAXES,
    ("Total", "total", MONEY, 14),
    ("Warnings", "warnings", None, 48),
    ("Access key", "key", None, 48),
]
ITEMS = [
    ("Issued on", "issued_on", DAY, 12),
    ("Number", "number", None, 10),
    ("Supplier", "supplier_name", None, 36),
    ("Line", "line", None, 8),
    ("Description", "description", None, 48),
    ("NCM", "ncm", None, 11),
    ("Category", "category", None, 26),
    ("Unit", "unit", None, 10),
    ("Quantity", "quantity", QUANTITY, 12),
    ("Unit price", "unit_price", MONEY, 14),
    ("Discount", "discount", MONEY, 12),
    *TAXES,
    ("Total", "total", MONEY, 14),
]


def workbook(invoices: list[dict], items: list[dict], lang: str) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for invoice in invoices:
        kinds = dict.fromkeys(issue["kind"] for issue in invoice["issues"])
        invoice["warnings"] = "; ".join(translate(ISSUES[kind], lang) for kind in kinds)
    for item in items:
        item["category"] = translate(item["category"] or "Unclassified", lang)
    _sheet(book, translate("Invoices", lang), INVOICES, invoices, lang)
    _sheet(book, translate("Items", lang), ITEMS, items, lang)
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def _sheet(book: Workbook, title: str, columns: list[tuple], rows: list[dict], lang: str) -> None:
    sheet = book.create_sheet(title)
    for c, (header, _, _, width) in enumerate(columns, 1):
        sheet.cell(1, c, translate(header, lang)).font = Font(bold=True)
        sheet.column_dimensions[get_column_letter(c)].width = width
    for r, row in enumerate(rows, 2):
        for c, (_, name, number_format, _) in enumerate(columns, 1):
            cell = sheet.cell(r, c, row[name])
            if number_format:
                cell.number_format = number_format
            # A supplier can name a product "=HYPERLINK(...)", which would run when the file opens.
            if isinstance(row[name], str):
                cell.data_type = "s"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
