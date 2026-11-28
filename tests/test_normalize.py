from decimal import Decimal

import pytest

from vlmdoc.normalize import is_blank, parse_date, parse_number, values_equal


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (12, "12"),
        (12.5, "12.5"),
        ("1,234.56", "1234.56"),
        ("1.234,56 €", "1234.56"),
        ("$12.50", "12.50"),
        ("12,50", "12.50"),
        ("60.000", "60000"),
        ("1,234", "1234"),
        ("1.234.567", "1234567"),
        ("0.125", "0.125"),
        ("8.25%", "8.25"),
        ("-3,00", "-3.00"),
        ("1 234,00", "1234.00"),
        ("Rp 45.500,-", "45500"),
    ],
)
def test_parse_number(raw, expected):
    assert parse_number(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["", "abc", "2 x 3 pcs 4", True, float("nan")])
def test_parse_number_rejects(raw):
    assert parse_number(raw) is None


def test_only_iso_dates():
    assert parse_date("2026-03-05") is not None
    assert parse_date("2026-03-05T00:00:00") == parse_date("2026-03-05")
    assert parse_date("05.03.2026") is None
    assert not values_equal("date", "2026-03-05", "March 5, 2026")


@pytest.mark.parametrize(
    ("kind", "truth", "predicted", "same"),
    [
        ("money", 20.0, "20,00 €", True),
        ("money", 20.0, 20.01, False),
        ("number", 19, "19%", True),
        ("text", "Alder Bakery", "  alder   BAKERY. ", True),
        ("text", "Alder Bakery", "Alder Baker", False),
        ("code", "INV-0042", "#inv-0042", True),
        ("code", "INV-0042", "INV 0042", False),
        ("code", "DE 123 456 789", "DE123456789", True),
        ("currency", "EUR", "€", True),
        ("currency", "USD", "GBP", False),
    ],
)
def test_values_equal(kind, truth, predicted, same):
    assert values_equal(kind, truth, predicted) is same


def test_blank_values():
    assert all(is_blank(v) for v in (None, "", " ", "null", "N/A"))
    assert not is_blank(0) and not is_blank("0")


def test_unknown_kind():
    with pytest.raises(ValueError, match="unknown field kind"):
        values_equal("colour", 1, 1)
