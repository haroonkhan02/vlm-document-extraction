import json

import pytest
from PIL import Image

from vlmdoc.backends import FakeBackend
from vlmdoc.check_report import judge_reply, render, tally
from vlmdoc.checks import failed_checks, review
from vlmdoc.extract import extract, main
from vlmdoc.synth.records import sample_record


@pytest.mark.parametrize("seed", range(40))
def test_true_invoices_pass_every_check(seed):
    assert failed_checks(sample_record(seed).truth) == []


def _invoice(**changes):
    truth = json.loads(json.dumps(sample_record(3).truth))
    truth.update(changes)
    return truth


def test_a_misread_amount_breaks_two_checks():
    data = _invoice()
    data["line_items"][0]["amount"] += 10
    failed = failed_checks(data)
    assert "row 1: quantity x unit price is not the amount" in failed
    assert "line amounts do not add up to the subtotal" in failed


def test_totals_rate_and_dates():
    data = _invoice(total=1.0, tax_rate=99.0, invoice_date="2025-05-10", due_date="2025-05-01")
    assert failed_checks(data) == [
        "subtotal, shipping and tax do not add up to the total",
        "tax amount does not match the tax rate",
        "due date is before the invoice date",
    ]


def test_missing_values_are_not_checked():
    assert failed_checks({"line_items": None, "total": 5}) == []
    assert failed_checks({"line_items": [{"amount": None}], "subtotal": 3}) == []


def test_a_wrong_name_passes():
    assert failed_checks(_invoice(customer_name="Someone Else")) == []


def test_receipts_only_check_rows_and_subtotal():
    data = {"line_items": [{"amount": 5000}], "subtotal": 5000, "tax_amount": 500, "total": 9}
    assert failed_checks(data, "receipt") == []
    assert failed_checks(dict(data, subtotal=6000), "receipt")


def test_review_lists_schema_and_parse_problems():
    data, reasons = review(json.dumps(_invoice(currency="yen")))
    assert data and any(reason.startswith("schema: currency") for reason in reasons)
    assert review("sorry") == (None, ["no JSON object in the reply"])


def test_flags_are_tallied_against_the_truth():
    truth = _invoice()
    replies = [truth, _invoice(customer_name="Other"), _invoice(total=1.0)]
    rows = [judge_reply(truth, json.dumps(r), "invoice") for r in replies]
    result = tally(rows)
    assert result["wrong"] == 2
    either = result["signals"]["either"]
    assert (either["flagged"], either["caught"], either["wrong_but_passed"]) == (1, 1, 1)
    assert either["recall"] == pytest.approx(0.5)
    assert result["signals"]["schema"]["precision"] is None
    assert "| either | 1 | 1 | 100.0 % | 50.0 % |" in render(
        [{"run": "a", "set": "synth:test", **result}]
    )


def test_extract_reads_one_image(tmp_path):
    path = tmp_path / "page.png"
    Image.new("RGB", (60, 80), "white").save(path)
    backend = FakeBackend([json.dumps(_invoice(total=1.0))])
    result = extract(backend, path, "invoice", "rules", 10_000)
    assert result["image"] == "page.png" and result["data"]["total"] == 1.0
    assert len(result["check_by_hand"]) == 1


def test_extract_needs_an_existing_image(tmp_path):
    with pytest.raises(SystemExit):
        main([str(tmp_path / "none.png")])
