import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pytest
from PIL import ImageChops

from vlmdoc.config import LAYOUTS
from vlmdoc.normalize import parse_number, values_equal
from vlmdoc.schema import OPTIONAL_FIELDS, SCALAR_FIELDS, parse_reply
from vlmdoc.synth.canvas import Canvas
from vlmdoc.synth.degrade import degrade, perspective_coefficients, photo_corners
from vlmdoc.synth.layouts import PAGE, render
from vlmdoc.synth.locales import LOCALES, format_date
from vlmdoc.synth.records import MAX_ROWS, sample_record

SEEDS = range(300)


def decimal(value):
    return Decimal(str(value))


def test_records_follow_from_the_seed():
    assert sample_record(7).truth == sample_record(7).truth
    assert sample_record(7).truth != sample_record(8).truth


def test_truth_is_schema_valid_and_adds_up():
    for seed in SEEDS:
        truth = sample_record(seed).truth
        assert parse_reply(json.dumps(truth)).schema_valid
        for row in truth["line_items"]:
            exact = decimal(row["quantity"]) * decimal(row["unit_price"])
            assert decimal(row["amount"]) == exact.quantize(Decimal("0.01"), ROUND_HALF_UP)
        subtotal = sum(decimal(r["amount"]) for r in truth["line_items"])
        assert decimal(truth["subtotal"]) == subtotal
        tax = (subtotal * decimal(truth["tax_rate"]) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        assert decimal(truth["tax_amount"]) == tax
        extra = decimal(truth["shipping"] or 0)
        assert decimal(truth["total"]) == subtotal + extra + tax
        assert 1 <= len(truth["line_items"]) <= MAX_ROWS


def test_distractors_differ_from_the_answers():
    for seed in SEEDS:
        record = sample_record(seed)
        names = {record.ship_to, record.truth["customer_name"], record.truth["vendor_name"]}
        assert len(names) == 3
        assert record.order_date < record.invoice_date < date(2026, 10, 1)
        assert record.due_date is None or record.due_date > record.invoice_date


def test_optional_fields_are_sometimes_absent():
    truths = [sample_record(seed).truth for seed in SEEDS]
    for name in OPTIONAL_FIELDS:
        missing = sum(t[name] is None for t in truths)
        assert 0 < missing < len(truths)


def test_locale_formats():
    amount = Decimal("1234.5")
    assert LOCALES["US"].money(amount) == "$1,234.50"
    assert LOCALES["DE"].money(amount) == "1.234,50 €"
    assert LOCALES["GB"].money(amount, symbol=False) == "1,234.50"
    assert LOCALES["DE"].quantity(Decimal("2.50")) == "2,5"
    assert LOCALES["US"].quantity(Decimal("20")) == "20"
    day = sample_record(1).invoice_date.replace(year=2026, month=3, day=5)
    assert format_date(day, "us_numeric") == "03/05/2026"
    assert format_date(day, "uk_numeric") == "05/03/2026"
    assert format_date(day, "us_long") == "March 5, 2026"


def check_printed(record, page, layout):
    """Every true value must be readable on the page, and nothing absent is shown."""
    truth = record.truth
    tagged = {}
    for box in page.boxes:
        if box.tag:
            tagged.setdefault(box.tag, []).append(box.text)
    dates = {"invoice_date": record.invoice_date, "due_date": record.due_date}
    for name, kind in SCALAR_FIELDS.items():
        if name == "currency":
            if layout == "compact":
                assert tagged[name] == [truth[name]]
            else:
                assert record.locale.symbol in " ".join(tagged["total"])
        elif truth[name] is None:
            assert name not in tagged
        elif kind == "money":
            assert values_equal(kind, truth[name], parse_number(tagged[name][0]))
        elif kind == "date":
            assert format_date(dates[name], record.date_style) in tagged[name][0]
        elif name == "tax_rate":
            assert record.locale.quantity(decimal(truth[name])) in tagged[name][0]
        else:
            assert truth[name] in tagged[name][0]
    for i, row in enumerate(truth["line_items"]):
        assert tagged[f"line_items.{i}.description"] == [row["description"]]
        for field in ("quantity", "unit_price", "amount"):
            (shown,) = tagged[f"line_items.{i}.{field}"]
            if field == "quantity" and record.locale.code == "DE":
                shown = shown.replace(",", ".")
            assert parse_number(shown) == decimal(row[field])
    assert f"line_items.{len(truth['line_items'])}.amount" not in tagged


@pytest.mark.parametrize("layout", LAYOUTS)
def test_pages_show_the_truth_without_collisions(layout):
    for seed in range(120):
        record = sample_record(seed)
        page = render(record, layout)
        assert page.problems() == [], (seed, page.problems())
        check_printed(record, page, layout)


def test_longest_case_fits_every_layout():
    seed = next(
        s
        for s in range(5000)
        if len((t := sample_record(s).truth)["line_items"]) == MAX_ROWS
        and all(t[name] is not None for name in OPTIONAL_FIELDS)
    )
    for layout in LAYOUTS:
        assert render(sample_record(seed), layout).problems() == []


def test_canvas_reports_collisions_and_overflow():
    page = Canvas(600, 600)
    page.text(10, 10, "first line")
    page.text(30, 14, "second line")
    page.text(590, 300, "too long for the page")
    problems = page.problems()
    assert any(p.startswith("overlap") for p in problems)
    assert any(p.startswith("off the page") for p in problems)


@pytest.fixture(scope="module")
def page():
    return render(sample_record(3), "classic").image


@pytest.mark.parametrize("variant", ["scan", "photo"])
def test_degraded_pages_are_repeatable(page, variant):
    first, again = degrade(page, variant, 3), degrade(page, variant, 3)
    other = degrade(page, variant, 4)
    assert first.size == page.size
    assert ImageChops.difference(first, again).getbbox() is None
    assert ImageChops.difference(first, other).getbbox() is not None


def test_clean_is_untouched_and_unknown_variants_fail(page):
    assert degrade(page, "clean", 0) is page
    with pytest.raises(ValueError, match="unknown variant"):
        degrade(page, "fax", 0)


def test_photographed_pages_stay_inside_the_frame():
    width, height = PAGE
    for seed in range(2000):
        for x, y in photo_corners(np.random.default_rng(seed), width, height):
            assert 0 <= x <= width and 0 <= y <= height


def test_perspective_coefficients_map_target_back_to_source():
    source = [(0, 0), (10, 0), (10, 20), (0, 20)]
    target = [(1, 2), (9, 1), (8, 18), (2, 19)]
    a, b, c, d, e, f, g, h = perspective_coefficients(source, target)
    for (u, v), (x, y) in zip(source, target, strict=True):
        scale = g * x + h * y + 1
        assert (a * x + b * y + c) / scale == pytest.approx(u, abs=1e-9)
        assert (d * x + e * y + f) / scale == pytest.approx(v, abs=1e-9)
