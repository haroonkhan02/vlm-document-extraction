import json

import pytest

from vlmdoc.errors import analyse, categorise, document_errors, render
from vlmdoc.synth.records import sample_record

RECORD = sample_record(11)
TRUTH = RECORD.truth


@pytest.mark.parametrize(
    ("kind", "truth", "predicted", "label"),
    [
        ("text", "Alder Labs Ltd", None, "missed"),
        ("text", RECORD.truth["customer_name"], RECORD.ship_to, "took the ship-to company"),
        ("code", None, RECORD.customer_number, "invented: customer number"),
        ("code", "PO-1007", "P0-1OO7", "letter O and zero mixed up"),
        ("text", "Es Teh Manis", "Es Teh Manls", "near miss"),
        ("text", "Es Teh Manis", "Nasi", "different text"),
        ("money", 60000, 60.0, "off by a factor of 1000"),
        ("money", 10, 12, "wrong number"),
        ("money", 10, "ten", "not a number"),
        ("date", "2025-03-07", "07/03/2025", "not in ISO form"),
        ("date", "2025-03-07", "2025-07-03", "day and month swapped"),
        ("date", None, RECORD.order_date.isoformat(), "invented: order date"),
        ("date", None, RECORD.invoice_date.isoformat(), "invented: invoice date repeated"),
        ("date", "2000-01-01", "2001-02-03", "other date"),
    ],
)
def test_categories(kind, truth, predicted, label):
    assert categorise(kind, truth, predicted, RECORD) == label


def test_a_perfect_reply_has_no_errors():
    assert document_errors(TRUTH, TRUTH, "invoice", RECORD) == []


def test_rows_and_unreadable_replies():
    short = dict(TRUTH, line_items=TRUTH["line_items"][1:])
    assert document_errors(TRUTH, short, "invoice", RECORD) == [("line_items.row", "missing row")]
    extra = dict(TRUTH, line_items=[*TRUTH["line_items"], {"description": "x"}])
    assert ("line_items.row", "extra row") in document_errors(TRUTH, extra, "invoice", RECORD)
    assert document_errors(TRUTH, None, "invoice") == [("reply", "no readable JSON")]


def test_receipts_ignore_unlabelled_values():
    truth = {"line_items": [], "subtotal": None, "tax_amount": None, "total": 500}
    data = dict(truth, subtotal=400, total=5)
    assert document_errors(truth, data, "receipt") == [("total", "wrong number")]


def test_analysis_counts_and_report():
    labels = [{"id": "a", "seed": 11, "truth": TRUTH}]
    wrong = dict(TRUTH, customer_name=RECORD.ship_to)
    replies = [{"id": "a", "text": json.dumps(x)} for x in (TRUTH, wrong, wrong)]
    result = analyse(labels, replies, "synth")
    assert (result["images"], result["wrong_images"], result["errors"]) == (3, 2, 2)
    text = render([{"run": "r", "set": "synth:test", **result}], top=5)
    assert "| customer_name | took the ship-to company | 2 |" in text
