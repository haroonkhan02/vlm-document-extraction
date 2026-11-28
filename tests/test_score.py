import copy

import pytest

from vlmdoc.score import ROW, Counts, match_rows, score_document, summarise

TRUTH = {
    "vendor_name": "Northwind Tools",
    "vendor_tax_id": None,
    "customer_name": "Alder Bakery",
    "invoice_number": "INV-0042",
    "invoice_date": "2026-03-05",
    "due_date": None,
    "po_number": None,
    "currency": "EUR",
    "subtotal": 35.0,
    "shipping": None,
    "tax_rate": 19,
    "tax_amount": 6.65,
    "total": 41.65,
    "line_items": [
        {"description": "Hex key set", "quantity": 2, "unit_price": 10.0, "amount": 20.0},
        {"description": "Wood glue", "quantity": 3, "unit_price": 5.0, "amount": 15.0},
    ],
}
ANNOTATED = 9  # scalar fields with a value above
VALUES = ANNOTATED + 2 * 4


def predicted(**changes):
    data = copy.deepcopy(TRUTH)
    data.update(changes)
    return data


def test_perfect_prediction():
    score = score_document(TRUTH, predicted())
    assert score.exact
    assert score.total() == Counts(tp=VALUES, tn=4)
    assert score.fields[ROW] == Counts(tp=2)


def test_row_order_does_not_matter():
    score = score_document(TRUTH, predicted(line_items=TRUTH["line_items"][::-1]))
    assert score.exact


def test_wrong_missing_and_invented_values():
    guess = predicted(total=14.65, customer_name=None, po_number="PO-1")
    score = score_document(TRUTH, guess)
    assert score.fields["total"] == Counts(fp=1, fn=1)
    assert score.fields["customer_name"] == Counts(fn=1)
    assert score.fields["po_number"] == Counts(fp=1)
    assert not score.exact


def test_invented_value_can_be_ignored_for_partial_annotations():
    score = score_document(TRUTH, predicted(po_number="PO-1"), ignore_unannotated=True)
    assert score.fields["po_number"] == Counts() and score.exact


def test_missed_row_does_not_shift_the_others():
    score = score_document(TRUTH, predicted(line_items=TRUTH["line_items"][1:]))
    assert score.fields["line_items.amount"] == Counts(tp=1, fn=1)
    assert score.fields[ROW] == Counts(tp=1, fn=1)


def test_extra_row_counts_against_precision():
    extra = {"description": "Subtotal", "quantity": None, "unit_price": None, "amount": 35.0}
    guess = predicted(line_items=[*TRUTH["line_items"], extra])
    for ignore in (False, True):
        score = score_document(TRUTH, guess, ignore_unannotated=ignore)
        assert score.fields[ROW] == Counts(tp=2, fp=1)
        assert score.fields["line_items.amount"] == Counts(tp=2, fp=1)


def test_unreadable_reply_misses_everything():
    score = score_document(TRUTH, None)
    assert score.total() == Counts(fn=VALUES, tn=4)
    assert not score.exact


@pytest.mark.parametrize("rows", [None, "two items", [1, 2]])
def test_malformed_rows_are_treated_as_missing(rows):
    score = score_document(TRUTH, predicted(line_items=rows))
    assert score.fields[ROW] == Counts(fn=2)


def test_matching_prefers_the_row_with_more_equal_fields():
    kinds = {"description": "text", "quantity": "number", "amount": "money"}
    truth = [
        {"description": "Cable 2 m", "quantity": 1, "amount": 4},
        {"description": "Cable 5 m", "quantity": 3, "amount": 9},
    ]
    # right numbers, descriptions swapped: two equal fields beat one
    guess = [
        {"description": "Cable 2 m", "quantity": 3, "amount": 9},
        {"description": "Cable 5 m", "quantity": 1, "amount": 4},
    ]
    assert sorted(match_rows(truth, guess, kinds)) == [(0, 1), (1, 0)]
    assert match_rows(truth, [], kinds) == [(0, None), (1, None)]


def test_summary_and_ratios():
    summary = summarise([score_document(TRUTH, predicted()), score_document(TRUTH, None)])
    assert (summary.documents, summary.exact) == (2, 1)
    assert summary.overall.precision == 1.0
    assert summary.overall.recall == 0.5
    assert summary.overall.f1 == pytest.approx(2 / 3)
    assert summary.fields["po_number"].precision is None
    with pytest.raises(ValueError):
        summarise([])
