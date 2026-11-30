"""The instructions sent with each image. All backends get exactly the same text.

``basic`` names the keys and nothing else. ``rules`` adds how to read dates and
numbers and which text belongs to which key. ``examples`` adds worked examples for
the mistakes ``rules`` still made on the dev splits. All three were compared on the
dev splits only (reports/prompt_dev.md), and ``CHOSEN`` records the result. On
invoices ``examples`` read more dates correctly but made the model rename the
``description`` key, so the plainer ``rules`` was kept there.

``roles`` is an invoice-only follow-up for the 4B model, which took the delivery
company for the customer and the customer number for a purchase order. It was written
from its replies on the dev split. ``slots`` goes further and asks for the customer
number under its own key, which the parser then drops, so the model has somewhere to
put it other than ``po_number`` (reports/prompt_dev_4b.md).
"""

from __future__ import annotations

import hashlib

TASKS = ("invoice", "receipt")
STYLES = ("basic", "rules", "examples", "roles", "slots")
CHOSEN = {"invoice": "rules", "receipt": "examples"}

_INVOICE_BASIC = """\
Extract the data from this invoice image. Reply with one JSON object and nothing else.

Keys: vendor_name, vendor_tax_id, customer_name, invoice_number, invoice_date, due_date,
po_number, currency, subtotal, shipping, tax_rate, tax_amount, total, line_items.
line_items is a list of objects with the keys description, quantity, unit_price, amount.
"""

_INVOICE_RULES = """\
Extract the data from this invoice image. Reply with one JSON object and nothing else,
with exactly these keys:

- vendor_name: string, the company that issued the invoice
- vendor_tax_id: string or null, the issuer's tax or VAT number
- customer_name: string, the company being billed (not a separate delivery address)
- invoice_number: string
- invoice_date: string "YYYY-MM-DD", the date of the invoice (not the order date)
- due_date: string "YYYY-MM-DD" or null
- po_number: string or null, the purchase order or customer order reference
- currency: "USD", "EUR" or "GBP"
- subtotal: number, the net amount before shipping and tax
- shipping: number or null
- tax_rate: number, in percent (19 for 19 %)
- tax_amount: number
- total: number, the amount to pay
- line_items: list with one object per table row, each with the keys
  description (string), quantity (number), unit_price (number), amount (number)

Rules:
- Copy names, identifiers and descriptions exactly as printed.
- Convert dates to YYYY-MM-DD. German invoices print day.month.year, British invoices
  day/month/year and US invoices month/day/year.
- Write numbers as plain JSON numbers: no currency symbols, no thousands separators,
  a dot as the decimal mark. A printed "1.234,50" is 1234.5.
- Use null for a value that is not printed. Do not calculate or guess it.
"""

_RECEIPT_BASIC = """\
Extract the data from this receipt photo. Reply with one JSON object and nothing else.

Keys: line_items, subtotal, tax_amount, total.
line_items is a list of objects with the keys description, quantity, unit_price, amount.
"""

_RECEIPT_RULES = """\
Extract the data from this photo of a shop or restaurant receipt from Indonesia.
Reply with one JSON object and nothing else, with exactly these keys:

- line_items: list with one object per purchased item, each with the keys
  description (string), quantity (number or null), unit_price (number or null),
  amount (number or null, the price of the whole line)
- subtotal: number or null
- tax_amount: number or null
- total: number or null, the amount to pay

Rules:
- Every printed line with its own price is an item, including add-ons and extras.
- Subtotal, tax, service charge, discount, total, payment and change lines are not items.
- Amounts are in rupiah. Both "." and "," separate thousands, so "60.000" and "60,000"
  are both the number 60000. Write plain JSON integers without separators.
- unit_price is only the price of one piece when it is printed separately; otherwise null.
- Use null for a value that is not printed. Do not calculate or guess it.
"""

_INVOICE_EXAMPLES = (
    _INVOICE_RULES
    + """\
- Never copy a date in its printed form. British "07/03/2025" is "2025-03-07", US
  "07/03/2025" is "2025-07-03", German "07.03.2025" is "2025-03-07" and
  "7 March 2025" is "2025-03-07".
- Many invoices print no due date. Then due_date is null; never repeat another date.
"""
)

_INVOICE_ROLES = (
    _INVOICE_RULES
    + """\
- Two other companies than the issuer may be printed. customer_name is the one under
  the billing heading, such as "Bill to", "Billed to" or "Sold to". The one under
  "Ship to" or "Delivered to" only receives the goods: never use it as customer_name.
- po_number is only a purchase order or order reference, labelled like "PO number",
  "Order ref" or "P.O.". A customer or account number ("Customer no.", "Account",
  "Cust") is not one. If no order reference is printed, po_number is null.
"""
)

_INVOICE_SLOTS = (
    _INVOICE_ROLES
    + """\
- Add one more key, customer_number: string or null, the customer or account number.
"""
)

_RECEIPT_EXAMPLES = (
    _RECEIPT_RULES
    + """\
- description is the name of the item only. For a line "2 ICED TEA @5,000  10,000" it is
  "ICED TEA", with quantity 2, unit_price 5000 and amount 10000.
"""
)

_PROMPTS = {
    ("invoice", "basic"): _INVOICE_BASIC,
    ("invoice", "rules"): _INVOICE_RULES,
    ("receipt", "basic"): _RECEIPT_BASIC,
    ("receipt", "rules"): _RECEIPT_RULES,
    ("invoice", "examples"): _INVOICE_EXAMPLES,
    ("receipt", "examples"): _RECEIPT_EXAMPLES,
    ("invoice", "roles"): _INVOICE_ROLES,
    ("invoice", "slots"): _INVOICE_SLOTS,
}


def styles_for(task: str) -> tuple[str, ...]:
    return tuple(style for style in STYLES if (task, style) in _PROMPTS)


def prompt_text(task: str, style: str) -> str:
    try:
        return _PROMPTS[task, style]
    except KeyError:
        raise ValueError(
            f"unknown prompt {task!r}/{style!r}: tasks {TASKS}, styles {STYLES}"
        ) from None


def prompt_sha(task: str, style: str) -> str:
    """Short fingerprint stored with a run, so replies are never mixed across wordings."""
    return hashlib.sha256(prompt_text(task, style).encode()).hexdigest()[:12]
