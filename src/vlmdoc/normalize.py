"""Compare predicted and true values by meaning, not by spelling.

Value accuracy is judged here; whether the model respected the output types is
judged by the schema check. So "1.234,50 €" counts as the right amount even
though it is not a valid JSON number.
"""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation

MONEY_TOLERANCE = Decimal("0.005")
_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP"}
_NUMBER = re.compile(r"-?\d[\d.,' ]*")


def is_blank(value: object) -> bool:
    if value is None:
        return True
    return isinstance(value, str) and value.strip().casefold() in ("", "null", "none", "n/a")


def text_key(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    return " ".join(text.split()).strip(" .,:;")


def code_key(value: object) -> str:
    """Identifiers: ignore spacing, case and a leading '#'."""
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    return "".join(text.split()).lstrip("#")


def parse_number(value: object) -> Decimal | None:
    """Read a number as printed in en-US or de-DE style.

    A single separator followed by exactly three digits is a thousands separator
    ("60.000" is sixty thousand): amounts are printed with two decimals at most.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float | Decimal):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return Decimal(str(value))
    matches = _NUMBER.findall(str(value))
    if len(matches) != 1:
        return None
    text = matches[0].replace(" ", "").replace("'", "").rstrip(".,")
    dots, commas = text.count("."), text.count(",")
    if dots and commas:
        decimal_mark = "." if text.rfind(".") > text.rfind(",") else ","
        grouping = "," if decimal_mark == "." else "."
        text = text.replace(grouping, "").replace(decimal_mark, ".")
    elif dots or commas:
        mark = "." if dots else ","
        head, _, tail = text.rpartition(mark)
        grouped = text.count(mark) > 1 or (len(tail) == 3 and head.lstrip("-") not in ("", "0"))
        text = text.replace(mark, "") if grouped else text.replace(mark, ".")
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def parse_date(value: object) -> date | None:
    """ISO dates only: converting the printed date is part of the task."""
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def currency_key(value: object) -> str:
    text = str(value).strip()
    return _SYMBOLS.get(text, text.upper())


def values_equal(kind: str, truth: object, predicted: object) -> bool:
    """True when two non-blank values mean the same thing."""
    if kind in ("money", "number"):
        a, b = parse_number(truth), parse_number(predicted)
        return a is not None and b is not None and abs(a - b) < MONEY_TOLERANCE
    if kind == "date":
        a_date, b_date = parse_date(truth), parse_date(predicted)
        return a_date is not None and a_date == b_date
    if kind == "currency":
        return currency_key(truth) == currency_key(predicted)
    if kind == "code":
        return code_key(truth) == code_key(predicted)
    if kind == "text":
        return text_key(truth) == text_key(predicted)
    raise ValueError(f"unknown field kind: {kind}")
