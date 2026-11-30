"""Checks that need no ground truth: does an extracted document agree with itself?

A receipt or invoice carries redundant numbers, so a misread digit often breaks a
sum. A value copied from the wrong place does not, which is the limit of this kind
of check (reports/consistency_checks.md measures both).
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from vlmdoc.normalize import is_blank, parse_date, parse_number
from vlmdoc.schema import parse_reply

# printed amounts are rounded to the cent, so allow one cent of difference
TOLERANCE = Decimal("0.011")


def _number(document: Mapping, name: str) -> Decimal | None:
    value = document.get(name)
    return None if is_blank(value) else parse_number(value)


def _differs(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) > TOLERANCE


def _row_checks(rows: list) -> list[str]:
    failed = []
    for index, row in enumerate(rows, 1):
        quantity, price, amount = (_number(row, k) for k in ("quantity", "unit_price", "amount"))
        if None not in (quantity, price, amount) and _differs(quantity * price, amount):
            failed.append(f"row {index}: quantity x unit price is not the amount")
    return failed


def failed_checks(data: Mapping, task: str = "invoice") -> list[str]:
    """Names of the checks that fail. A check with a missing input is skipped."""
    listed = data.get("line_items")
    rows = [r for r in listed if isinstance(r, Mapping)] if isinstance(listed, list) else []
    failed = _row_checks(rows)
    amounts = [_number(row, "amount") for row in rows]
    subtotal, tax, total = (_number(data, k) for k in ("subtotal", "tax_amount", "total"))
    complete = bool(rows) and None not in amounts and subtotal is not None
    if complete and _differs(sum(amounts, Decimal(0)), subtotal):
        failed.append("line amounts do not add up to the subtotal")
    if task != "invoice":
        return failed  # receipts add service charges and discounts that are not extracted
    shipping = _number(data, "shipping") or Decimal(0)
    if None not in (subtotal, tax, total) and _differs(subtotal + shipping + tax, total):
        failed.append("subtotal, shipping and tax do not add up to the total")
    rate = _number(data, "tax_rate")
    if None not in (subtotal, rate, tax) and _differs(subtotal * rate / 100, tax):
        failed.append("tax amount does not match the tax rate")
    issued, due = (parse_date(data.get(k)) for k in ("invoice_date", "due_date"))
    if issued and due and due < issued:
        failed.append("due date is before the invoice date")
    return failed


def review(text: str, task: str = "invoice") -> tuple[dict | None, list[str]]:
    """Parsed data and every reason to look at this reply by hand."""
    reply = parse_reply(text, task)
    if reply.data is None:
        return None, list(reply.errors)
    reasons = [f"schema: {error}" for error in reply.errors]
    return reply.data, reasons + failed_checks(reply.data, task)
