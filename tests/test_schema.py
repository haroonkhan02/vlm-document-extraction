import json

import pytest

from vlmdoc.schema import ITEM_FIELDS, SCALAR_FIELDS, invoice_schema, parse_reply, validate


def invoice(**changes):
    data = {
        "vendor_name": "Northwind Tools",
        "vendor_tax_id": None,
        "customer_name": "Alder Bakery",
        "invoice_number": "INV-0042",
        "invoice_date": "2026-03-05",
        "due_date": "2026-04-04",
        "po_number": None,
        "currency": "EUR",
        "subtotal": 20.0,
        "shipping": None,
        "tax_rate": 19,
        "tax_amount": 3.8,
        "total": 23.8,
        "line_items": [
            {"description": "Hex key set", "quantity": 2, "unit_price": 10.0, "amount": 20.0}
        ],
    }
    data.update(changes)
    return data


def test_valid_invoice_and_required_keys():
    assert validate(invoice()) == []
    assert set(invoice_schema()["required"]) == set(SCALAR_FIELDS) | {"line_items"}
    item = invoice_schema()["properties"]["line_items"]["items"]
    assert item["required"] == list(ITEM_FIELDS)


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"total": "23.80"}, "total"),
        ({"invoice_date": "05.03.2026"}, "invoice_date"),
        ({"currency": "euro"}, "currency"),
        ({"vendor_name": None}, "vendor_name"),
        ({"line_items": [{"description": "x"}]}, "line_items.0"),
        ({"notes": "paid"}, "<root>"),
    ],
)
def test_schema_violations_name_the_field(changes, field):
    errors = validate(invoice(**changes))
    assert errors and errors[0].startswith(field)


def test_clean_reply():
    reply = parse_reply(json.dumps(invoice()))
    assert reply.clean and reply.schema_valid


@pytest.mark.parametrize(
    "wrapper", ["```json\n{}\n```", "Here is the data:\n{}", "{}\nLet me know."]
)
def test_wrapped_reply_is_found_but_not_clean(wrapper):
    reply = parse_reply(wrapper.replace("{}", json.dumps(invoice())))
    assert reply.data == invoice()
    assert not reply.clean and reply.schema_valid


def test_invalid_types_keep_the_data():
    reply = parse_reply(json.dumps(invoice(total="23,80")))
    assert reply.data is not None and not reply.schema_valid


def test_truncated_reply_does_not_return_an_inner_object():
    text = json.dumps(invoice())[:-1]
    reply = parse_reply(text)
    assert reply.data is None and "ends inside" in reply.errors[0]


@pytest.mark.parametrize("text", ["", "I cannot read this image.", "[1, 2]", "{oops}"])
def test_reply_without_an_object(text):
    reply = parse_reply(text)
    assert reply.data is None and not reply.schema_valid


def test_auxiliary_keys_are_dropped_before_the_schema_check():
    reply = parse_reply('{"customer_number": "C-1", "po_number": null}')
    assert reply.data == {"po_number": None}
    assert not any("customer_number" in error for error in reply.errors)
