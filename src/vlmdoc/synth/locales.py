"""How three kinds of invoice print money, dates and tax. All places are invented."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


@dataclass(frozen=True)
class Locale:
    code: str
    currency: str
    symbol: str
    symbol_after: bool
    thousands: str
    decimal: str
    date_styles: tuple[str, ...]
    tax_label: str
    tax_rates: tuple[str, ...]
    tax_id_label: str
    suffixes: tuple[str, ...]
    cities: tuple[str, ...]

    def number(self, value: Decimal, places: int = 2) -> str:
        text = f"{value:,.{places}f}"
        return text.replace(",", "\0").replace(".", self.decimal).replace("\0", self.thousands)

    def money(self, value: Decimal, symbol: bool = True) -> str:
        text = self.number(value)
        if not symbol:
            return text
        return f"{text} {self.symbol}" if self.symbol_after else f"{self.symbol}{text}"

    def quantity(self, value: Decimal) -> str:
        """Whole numbers without decimals; fractions with the local decimal mark."""
        text = format(value.normalize(), "f")
        return text.replace(".", self.decimal)

    def tax_id(self, rng: random.Random) -> tuple[str, str]:
        """(value as it belongs in the JSON, line as printed)."""
        digits = lambda n: "".join(rng.choice("0123456789") for _ in range(n))  # noqa: E731
        if self.code == "US":
            value = f"{digits(2)}-{digits(7)}"
        elif self.code == "DE":
            value = f"DE{digits(9)}"
        else:
            value = f"GB {digits(3)} {digits(4)} {digits(2)}"
        return value, f"{self.tax_id_label}: {value}"

    def street(self, rng: random.Random) -> str:
        name = rng.choice(STREETS)
        number = rng.randint(2, 240)
        if self.code == "DE":
            return f"{name}weg {number}"
        return f"{number} {name} {rng.choice(('Road', 'Street', 'Lane', 'Avenue'))}"

    def city(self, rng: random.Random) -> str:
        city = rng.choice(self.cities)
        if self.code == "US":
            return f"{city}, {rng.choice(('OH', 'OR', 'VT', 'IA'))} {rng.randint(10000, 99899)}"
        if self.code == "DE":
            return f"{rng.randint(10000, 98999)} {city}, Germany"
        letters = "".join(rng.choice("ABDEFGHJLNPRSTUW") for _ in range(2))
        return f"{city} {letters[0]}{rng.randint(1, 19)} {rng.randint(1, 9)}{letters}, UK"


def format_date(day: date, style: str) -> str:
    month = MONTHS[day.month - 1]
    return {
        "iso": day.isoformat(),
        "us_numeric": f"{day.month:02d}/{day.day:02d}/{day.year}",
        "uk_numeric": f"{day.day:02d}/{day.month:02d}/{day.year}",
        "dotted": f"{day.day:02d}.{day.month:02d}.{day.year}",
        "us_long": f"{month} {day.day}, {day.year}",
        "us_short": f"{month[:3]} {day.day}, {day.year}",
        "uk_long": f"{day.day} {month} {day.year}",
        "uk_short": f"{day.day} {month[:3]} {day.year}",
    }[style]


STREETS = [
    "Alder",
    "Birch",
    "Cedar",
    "Foundry",
    "Harbour",
    "Linden",
    "Maple",
    "Mill",
    "Orchard",
    "Quarry",
    "River",
    "Station",
    "Tanner",
    "Willow",
]

LOCALES = {
    "US": Locale(
        "US",
        "USD",
        "$",
        False,
        ",",
        ".",
        ("us_numeric", "us_long", "us_short", "iso"),
        "Sales tax",
        ("6", "7.25", "8.25"),
        "EIN",
        ("LLC", "Inc.", "Co."),
        ("Millbrook", "Cedar Falls", "Port Ellery", "Granite Bend"),
    ),
    "DE": Locale(
        "DE",
        "EUR",
        "€",
        True,
        ".",
        ",",
        ("dotted", "uk_long", "iso"),
        "VAT",
        ("7", "19"),
        "VAT ID",
        ("GmbH", "KG", "AG"),
        ("Birkenfelde", "Neuhafen", "Eichstadt", "Rosental"),
    ),
    "GB": Locale(
        "GB",
        "GBP",
        "£",
        False,
        ",",
        ".",
        ("uk_numeric", "uk_long", "uk_short"),
        "VAT",
        ("5", "20"),
        "VAT Reg No",
        ("Ltd", "LLP", "PLC"),
        ("Ashcombe", "Wrenford", "Hollowmere", "Stanwick"),
    ),
}
