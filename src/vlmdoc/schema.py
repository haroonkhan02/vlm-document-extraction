"""The target JSON for one document, and how a model reply is turned into it."""

from __future__ import annotations

import json
from dataclasses import dataclass

from jsonschema import Draft202012Validator

# field name -> kind of value; the kind decides how two values are compared
SCALAR_FIELDS = {
    "vendor_name": "text",
    "vendor_tax_id": "code",
    "customer_name": "text",
    "invoice_number": "code",
    "invoice_date": "date",
    "due_date": "date",
    "po_number": "code",
    "currency": "currency",
    "subtotal": "money",
    "shipping": "money",
    "tax_rate": "number",
    "tax_amount": "money",
    "total": "money",
}
ITEM_FIELDS = {
    "description": "text",
    "quantity": "number",
    "unit_price": "money",
    "amount": "money",
}
# not every document prints these; the right answer is then null
OPTIONAL_FIELDS = frozenset({"vendor_tax_id", "due_date", "po_number", "shipping"})
CURRENCIES = ("USD", "EUR", "GBP")
# keys a prompt may ask for only to keep their values out of other fields; never scored
AUXILIARY_KEYS = ("customer_number",)
# the scalar fields a CORD receipt labels
RECEIPT_FIELDS = ("subtotal", "tax_amount", "total")


def _property(name: str, kind: str) -> dict:
    if kind in ("money", "number"):
        spec: dict = {"type": "number"}
    elif kind == "date":
        spec = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
    elif kind == "currency":
        spec = {"type": "string", "enum": list(CURRENCIES)}
    else:
        spec = {"type": "string"}
    if name in OPTIONAL_FIELDS:
        return {"anyOf": [spec, {"type": "null"}]}
    return spec


def _object(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def invoice_schema() -> dict:
    """JSON Schema of the expected output. Every key is required; optional ones may be null."""
    properties = {name: _property(name, kind) for name, kind in SCALAR_FIELDS.items()}
    item = _object({name: _property(name, kind) for name, kind in ITEM_FIELDS.items()})
    properties["line_items"] = {"type": "array", "items": item}
    return _object(properties)


def receipt_schema() -> dict:
    """The part of the invoice that CORD labels. Receipts often omit values, so any may be null."""
    nullable = lambda kind: {"anyOf": [_property("", kind), {"type": "null"}]}  # noqa: E731
    item = _object({name: nullable(kind) for name, kind in ITEM_FIELDS.items()})
    properties: dict = {name: nullable("money") for name in RECEIPT_FIELDS}
    properties["line_items"] = {"type": "array", "items": item}
    return _object(properties)


# task name -> validator
_VALIDATORS = {
    "invoice": Draft202012Validator(invoice_schema()),
    "receipt": Draft202012Validator(receipt_schema()),
}


def validate(data: object, task: str = "invoice") -> list[str]:
    """Schema violations as short messages, in a stable order. Empty means valid."""
    errors = sorted(_VALIDATORS[task].iter_errors(data), key=lambda e: [str(p) for p in e.path])
    return [f"{'.'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors]


@dataclass(frozen=True)
class Reply:
    data: dict | None  # the JSON object found in the reply, if any
    clean: bool  # the reply was that object and nothing else
    errors: tuple[str, ...]  # parse or schema errors

    @property
    def schema_valid(self) -> bool:
        return self.data is not None and not self.errors


def _first_object(text: str) -> dict | None:
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            value, end = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            start = text.find("{", start + 1)
            continue
        if isinstance(value, dict):
            return value
        start = text.find("{", end)
    return None


def _truncated(text: str) -> bool:
    return text.count("{") > text.count("}")


def parse_reply(text: str, task: str = "invoice") -> Reply:
    """Find the JSON object in a model reply and check it against the schema.

    A reply cut off mid-object is a failure, even if an inner object (one line
    item, say) happens to be complete.
    """
    stripped = text.strip()
    try:
        value = json.loads(stripped)
        clean = isinstance(value, dict)
    except json.JSONDecodeError:
        value, clean = None, False
    if not clean:
        if _truncated(stripped):
            return Reply(None, False, ("reply ends inside a JSON object",))
        value = _first_object(stripped)
    if value is None:
        return Reply(None, False, ("no JSON object in the reply",))
    value = {key: item for key, item in value.items() if key not in AUXILIARY_KEYS}
    return Reply(value, clean, tuple(validate(value, task)))
