"""Four invoice designs. They differ in labels, reading order and column order."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal

from vlmdoc.synth.canvas import GREY, Canvas
from vlmdoc.synth.locales import format_date
from vlmdoc.synth.records import Record

PAGE = (1240, 1754)  # A4 at about 150 dpi
LEFT, RIGHT = 80, 1160
WHITE = (255, 255, 255)


class Text:
    """The record's values as this invoice prints them."""

    def __init__(self, record: Record, symbol: bool = True):
        self.record, self.truth, self.symbol = record, record.truth, symbol

    def money(self, value: float) -> str:
        return self.record.locale.money(Decimal(str(value)), self.symbol)

    def date(self, day) -> str:
        return format_date(day, self.record.date_style)

    @property
    def rate(self) -> str:
        return self.record.locale.quantity(Decimal(str(self.truth["tax_rate"])))

    def cells(self, row: dict) -> dict[str, str]:
        return {
            "description": row["description"],
            "quantity": self.record.locale.quantity(Decimal(str(row["quantity"]))),
            "unit_price": self.money(row["unit_price"]),
            "amount": self.money(row["amount"]),
        }

    def totals(self, labels: tuple[str, str, str, str]) -> list[tuple[str, str, str]]:
        """(label, printed value, field) for subtotal, shipping, tax and total."""
        subtotal, shipping, tax, total = labels
        lines = [(subtotal, self.money(self.truth["subtotal"]), "subtotal")]
        if self.truth["shipping"] is not None:
            lines.append((shipping, self.money(self.truth["shipping"]), "shipping"))
        lines.append((tax, self.money(self.truth["tax_amount"]), "tax_amount"))
        lines.append((total, self.money(self.truth["total"]), "total"))
        return lines


def _table(
    page: Canvas,
    text: Text,
    y: float,
    columns: list[tuple[str, str, float, str]],
    step: int,
    size: int,
    stripe: tuple[int, int, int] | None = None,
) -> float:
    """Draw (heading, field, x, align) columns; return the y below the last row."""
    for heading, _, x, align in columns:
        page.text(x, y, heading, size, bold=True, align=align)
    page.line(LEFT, y + size + 12, RIGHT, y + size + 12)
    y += size + 26
    for i, row in enumerate(text.record.rows):
        if stripe and i % 2:
            page.rect(LEFT, y - 9, RIGHT, y + step - 10, stripe)
        cells = text.cells(row)
        for _, field, x, align in columns:
            page.text(x, y, cells[field], size, align=align, tag=f"line_items.{i}.{field}")
        y += step
    return y


def _totals(
    page: Canvas,
    lines: list[tuple[str, str, str]],
    y: float,
    x: float,
    step: int,
    size: int,
    right: float = RIGHT,
) -> float:
    for label, value, field in lines:
        bold = field == "total"
        if bold:
            page.line(x, y - 6, right, y - 6)
            y += 6
        # the tax rate appears only inside the label of the tax line
        label_tag = "tax_rate" if field == "tax_amount" else None
        page.text(x, y, label, size, bold=bold, tag=label_tag)
        page.text(right, y, value, size, bold=bold, align="right", tag=field)
        y += step
    return y


def classic(page: Canvas, record: Record) -> None:
    text, truth, locale = Text(record), record.truth, record.locale
    page.text(LEFT, 80, truth["vendor_name"], 36, bold=True, tag="vendor_name")
    for i, line in enumerate(record.vendor_lines):
        page.text(LEFT, 140 + 30 * i, line, 21)
    if record.tax_id_line:
        page.text(LEFT, 200, record.tax_id_line, 21, tag="vendor_tax_id")
    page.text(RIGHT, 80, "INVOICE", 44, bold=True, align="right")

    due = text.date(record.due_date) if record.due_date else "On receipt"
    meta = [
        ("Invoice No.", truth["invoice_number"], "invoice_number"),
        ("Invoice date", text.date(record.invoice_date), "invoice_date"),
        ("Order date", text.date(record.order_date), None),
        ("Due date", due, "due_date" if record.due_date else None),
        ("PO number", truth["po_number"], "po_number"),
        ("Customer no.", record.customer_number, None),
    ]
    y = 180
    for label, value, tag in meta:
        if value is None:
            continue
        page.text(740, y, label, 21, colour=GREY)
        page.text(RIGHT, y, value, 21, align="right", tag=tag)
        y += 34

    blocks = (
        (LEFT, "Bill to", truth["customer_name"], record.customer_lines, "customer_name"),
        (640, "Ship to", record.ship_to, record.ship_lines, None),
    )
    for x, title, name, lines, tag in blocks:
        page.text(x, 430, title, 20, bold=True, colour=GREY)
        page.text(x, 464, name, 23, tag=tag)
        for i, line in enumerate(lines):
            page.text(x, 500 + 30 * i, line, 21)

    columns = [
        ("Description", "description", LEFT, "left"),
        ("Qty", "quantity", 750, "right"),
        ("Unit price", "unit_price", 950, "right"),
        ("Amount", "amount", RIGHT, "right"),
    ]
    y = _table(page, text, 620, columns, step=42, size=21)
    page.line(LEFT, y, RIGHT, y)
    tax = f"{locale.tax_label} ({text.rate}%)"
    _totals(page, text.totals(("Subtotal", "Shipping", tax, "Total due")), y + 30, 740, 40, 22)
    page.text(LEFT, 1610, "Thank you for your business.", 20, colour=GREY)
    page.text(LEFT, 1642, "Please quote the invoice number with your payment.", 20, colour=GREY)


def modern(page: Canvas, record: Record) -> None:
    text, truth, locale = Text(record), record.truth, record.locale
    band = ((24, 78, 94), (52, 46, 92), (116, 52, 36))[record.seed % 3]
    page.rect(0, 0, page.width, 200, band)
    page.text(LEFT, 52, truth["vendor_name"], 36, bold=True, colour=WHITE, tag="vendor_name")
    page.text(LEFT, 122, ", ".join(record.vendor_lines), 20, colour=WHITE)
    if record.tax_id_line:
        page.text(LEFT, 154, record.tax_id_line, 20, colour=WHITE, tag="vendor_tax_id")
    page.text(LEFT, 240, "Tax invoice", 34, bold=True, colour=band)

    due = text.date(record.due_date) if record.due_date else "On receipt"
    top = [
        ("Reference", truth["invoice_number"], "invoice_number"),
        ("Issued", text.date(record.invoice_date), "invoice_date"),
        ("Payable by", due, "due_date" if record.due_date else None),
        ("Order ref", truth["po_number"], "po_number"),
    ]
    bottom = [
        ("Ordered on", text.date(record.order_date), None),
        ("Account", record.customer_number, None),
    ]
    for y, row in ((310, top), (400, bottom)):
        for i, (label, value, tag) in enumerate(r for r in row if r[1] is not None):
            page.text(LEFT + 280 * i, y, label, 18, colour=GREY)
            page.text(LEFT + 280 * i, y + 30, value, 22, tag=tag)

    blocks = (
        (LEFT, "Billed to", truth["customer_name"], record.customer_lines, "customer_name"),
        (640, "Delivered to", record.ship_to, record.ship_lines, None),
    )
    for x, title, name, lines, tag in blocks:
        page.text(x, 510, title, 18, colour=GREY)
        page.text(x, 540, name, 24, bold=True, tag=tag)
        for i, line in enumerate(lines):
            page.text(x, 578 + 30 * i, line, 21)

    columns = [
        ("Item", "description", LEFT + 14, "left"),
        ("Quantity", "quantity", 750, "right"),
        ("Rate", "unit_price", 940, "right"),
        ("Line total", "amount", RIGHT - 14, "right"),
    ]
    page.rect(LEFT, 680, RIGHT, 724, (232, 234, 238))
    y = _table(page, text, 690, columns, step=46, size=21, stripe=(244, 245, 247))
    tax = f"{locale.tax_label} at {text.rate}%"
    lines = text.totals(("Net", "Freight", tax, "Amount due"))
    _totals(page, lines, y + 36, 690, 44, 23, right=RIGHT - 14)
    page.text(
        LEFT, 1640, "Questions about this invoice? Contact our accounts team.", 20, colour=GREY
    )


def compact(page: Canvas, record: Record) -> None:
    text, truth, locale = Text(record, symbol=False), record.truth, record.locale
    page.text(LEFT, 70, truth["vendor_name"], 28, bold=True, tag="vendor_name")
    page.text(LEFT, 116, " - ".join(record.vendor_lines), 19)
    if record.tax_id_line:
        page.text(LEFT, 146, record.tax_id_line, 19, tag="vendor_tax_id")
    page.line(LEFT, 184, RIGHT, 184)

    due = text.date(record.due_date) if record.due_date else "on receipt"
    left = [
        ("Inv #:", truth["invoice_number"], "invoice_number"),
        ("Dt:", text.date(record.invoice_date), "invoice_date"),
        ("Due:", due, "due_date" if record.due_date else None),
        ("P.O.:", truth["po_number"], "po_number"),
    ]
    right = [
        ("Ordered:", text.date(record.order_date), None),
        ("Cust:", record.customer_number, None),
        ("All amounts in", locale.currency, "currency"),
    ]
    for x, rows in ((LEFT, left), (700, right)):
        for i, (label, value, tag) in enumerate(r for r in rows if r[1] is not None):
            page.pair(x, 208 + 32 * i, label, value, tag, size=19)

    blocks = (
        (LEFT, "SOLD TO", truth["customer_name"], record.customer_lines, "customer_name"),
        (700, "SHIP TO", record.ship_to, record.ship_lines, None),
    )
    for x, title, name, lines, tag in blocks:
        page.text(x, 366, title, 19, bold=True)
        page.text(x, 396, name, 19, tag=tag)
        for i, line in enumerate(lines):
            page.text(x, 424 + 28 * i, line, 19)

    columns = [
        ("Qty", "quantity", 160, "right"),
        ("Item", "description", 200, "left"),
        ("Price", "unit_price", 960, "right"),
        ("Total", "amount", RIGHT, "right"),
    ]
    y = _table(page, text, 530, columns, step=32, size=19)
    page.line(LEFT, y, RIGHT, y)
    tax = f"Tax {text.rate}%"
    total = f"TOTAL {locale.currency}"
    _totals(page, text.totals(("Subtotal", "Shipping", tax, total)), y + 20, 700, 32, 19)
    page.text(LEFT, y + 220, "E&OE. Goods remain our property until paid.", 18, colour=GREY)


def letter(page: Canvas, record: Record) -> None:
    """Held out of the development split: written like a business letter."""
    text, truth, locale = Text(record), record.truth, record.locale
    page.text(RIGHT, 80, truth["vendor_name"], 28, bold=True, align="right", tag="vendor_name")
    for i, line in enumerate(record.vendor_lines):
        page.text(RIGHT, 126 + 28 * i, line, 20, align="right")
    if record.tax_id_line:
        page.text(RIGHT, 182, record.tax_id_line, 20, align="right", tag="vendor_tax_id")

    page.text(LEFT, 270, truth["customer_name"], 23, tag="customer_name")
    for i, line in enumerate(record.customer_lines):
        page.text(LEFT, 304 + 30 * i, line, 21)
    day = text.date(record.invoice_date)
    page.text(RIGHT, 380, f"Date: {day}", 21, align="right", tag="invoice_date")

    page.text(LEFT, 450, f"Invoice {truth['invoice_number']}", 32, bold=True, tag="invoice_number")
    y = 520
    page.text(LEFT, y, f"Thank you for your order of {text.date(record.order_date)}.", 21)
    y += 34
    if truth["po_number"]:
        page.text(LEFT, y, f"Your reference: {truth['po_number']}", 21, tag="po_number")
        y += 34
    page.text(LEFT, y, f"Delivered to: {record.ship_to}, {record.ship_lines[0]}", 21)
    page.text(LEFT, y + 34, f"Customer number: {record.customer_number}", 21)

    columns = [
        ("Description", "description", LEFT, "left"),
        ("Unit price", "unit_price", 790, "right"),
        ("Qty", "quantity", 900, "right"),
        ("Amount", "amount", RIGHT, "right"),
    ]
    y = _table(page, text, 690, columns, step=40, size=21)
    page.line(LEFT, y, RIGHT, y)
    tax = f"{locale.tax_label} {text.rate} %"
    lines = text.totals(("Net amount", "Postage and packing", tax, "Amount payable"))
    y = _totals(page, lines, y + 28, 660, 38, 21)
    if record.due_date:
        sentence, tag = f"Please pay by {text.date(record.due_date)}.", "due_date"
    else:
        sentence, tag = "Payable on receipt.", None
    page.text(LEFT, y + 60, sentence, 21, tag=tag)
    page.text(LEFT, y + 130, "Kind regards,", 21)
    page.text(LEFT, y + 164, f"The accounts team at {truth['vendor_name']}", 21)


LAYOUT_FONTS = {"classic": "sans", "modern": "sans", "compact": "mono", "letter": "serif"}
DRAW: dict[str, Callable[[Canvas, Record], None]] = {
    "classic": classic,
    "modern": modern,
    "compact": compact,
    "letter": letter,
}


def render(record: Record, layout: str) -> Canvas:
    page = Canvas(*PAGE, family=LAYOUT_FONTS[layout])
    DRAW[layout](page, record)
    return page
