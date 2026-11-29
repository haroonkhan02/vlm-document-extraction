import json

import pytest

from vlmdoc.evaluate import f1_interval, grouped_f1, metrics, paired_difference, score_replies

ROW = {"description": "Tea", "quantity": 2, "unit_price": None, "amount": 10000}
TRUTH = {"line_items": [ROW], "subtotal": 10000, "tax_amount": None, "total": 10000}
LABELS = [{"id": f"r{i}", "truth": TRUTH, "layout": "a" if i < 2 else "b"} for i in range(4)]


def reply(number, variant="photo", text=None, **extra):
    row = {"id": f"r{number}", "variant": variant, "latency_s": 2.0, "output_tokens": 40}
    row["text"] = json.dumps(TRUTH) if text is None else text
    return row | extra


def test_receipts_ignore_values_without_a_label():
    extra = dict(TRUTH, tax_amount=500, line_items=[dict(ROW, unit_price=5000)])
    scored = score_replies([reply(0, text=json.dumps(extra))], LABELS, "receipt")
    assert scored[0].score.exact and scored[0].schema_valid


def test_unreadable_reply_misses_everything():
    rows = [reply(0), reply(1, text="sorry", stop_reason="max_tokens")]
    result = metrics(score_replies(rows, LABELS, "receipt"))
    assert (result["images"], result["parsed"], result["cut_off"], result["exact"]) == (2, 1, 1, 1)
    assert result["precision"] == 1.0 and result["recall"] == 0.5
    assert result["fields"]["total"] == {"f1": pytest.approx(2 / 3), "tp": 1, "fp": 0, "fn": 1}


def test_unknown_document():
    with pytest.raises(ValueError, match="unknown document"):
        score_replies([reply(9)], LABELS, "receipt")


def test_interval_brackets_the_estimate_and_repeats():
    rows = [reply(i, text="{}" if i == 0 else None) for i in range(4)]
    scored = score_replies(rows, LABELS, "receipt")
    low, high = f1_interval(scored)
    assert low <= metrics(scored)["f1"] <= high < 1.0001
    assert f1_interval(scored) == (low, high)


def test_paired_difference():
    good = score_replies([reply(i) for i in range(4)], LABELS, "receipt")
    bad = score_replies([reply(i, text="{}") for i in range(4)], LABELS, "receipt")
    assert paired_difference(bad, good) == (1.0, 1.0, 1.0)
    assert paired_difference(good, good) == (0.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="same images"):
        paired_difference(good, bad[:2])


def test_grouped_by_variant_and_layout():
    rows = [reply(0, "clean"), reply(0, "photo", text="{}"), reply(2, "clean")]
    scored = score_replies(rows, LABELS, "receipt")
    assert grouped_f1(scored, "variant") == {"clean": (1.0, 2), "photo": (0.0, 1)}
    assert set(grouped_f1(scored, "layout")) == {"a", "b"}
