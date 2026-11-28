"""Sample one invoice: the JSON a model should return, plus everything else printed."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from vlmdoc.synth.locales import LOCALES, Locale

MAX_ROWS = 9
CENT = Decimal("0.01")

NAME_HEADS = [
    "Northwind",
    "Alder",
    "Bluecrest",
    "Copperline",
    "Harbourside",
    "Juniper",
    "Kestrel",
    "Lumen",
    "Meridian",
    "Oakfield",
    "Pinewood",
    "Redstone",
    "Silverbrook",
    "Tamarack",
    "Vantage",
    "Willowby",
    "Yarrow",
    "Zephyr",
    "Granite",
    "Foxglove",
]
NAME_TAILS = [
    "Tools",
    "Supply",
    "Logistics",
    "Studio",
    "Foods",
    "Print",
    "Electric",
    "Workshop",
    "Systems",
    "Interiors",
    "Labs",
    "Hardware",
]

# (description, lowest price, highest price, billed by the hour). Near-identical
# entries are deliberate: reading "5 m" as "2 m" should count as an error.
CATALOGUE = (
    ("USB-C cable 1 m", 4, 12, False),
    ("USB-C cable 2 m", 6, 15, False),
    ("Ethernet cable Cat6 5 m", 5, 14, False),
    ("Ethernet cable Cat6 10 m", 9, 22, False),
    ("Stainless wood screws 4x40 (box of 200)", 6, 18, False),
    ("Stainless wood screws 5x60 (box of 100)", 7, 19, False),
    ("Hex key set, metric", 8, 25, False),
    ("Cordless drill 18 V", 59, 189, False),
    ("Replacement battery 18 V 4 Ah", 35, 95, False),
    ("Safety glasses, clear", 3, 14, False),
    ("Work gloves, size L", 4, 16, False),
    ("A4 copy paper, 80 g (5 reams)", 18, 42, False),
    ("Toner cartridge, black", 39, 120, False),
    ("Whiteboard markers (pack of 10)", 6, 17, False),
    ("Desk lamp, LED", 19, 64, False),
    ("Monitor arm, dual", 45, 140, False),
    ("Packing tape 48 mm x 66 m", 2, 6, False),
    ("Cardboard boxes 400x300x300", 1, 4, False),
    ("Pallet delivery surcharge", 25, 80, False),
    ("Arabica coffee beans 1 kg", 14, 32, False),
    ("Oat flour 25 kg", 22, 48, False),
    ("Acrylic paint, white 5 L", 24, 58, False),
    ("Paint roller set", 7, 21, False),
    ("Circuit breaker 16 A", 6, 19, False),
    ("Cable duct 2 m", 3, 11, False),
    ("On-site installation", 45, 95, True),
    ("Design consultation", 60, 140, True),
    ("Equipment maintenance", 40, 90, True),
    ("Software configuration", 55, 120, True),
    ("Technical support, remote", 35, 85, True),
)


@dataclass(frozen=True)
class Record:
    truth: dict  # the expected JSON
    locale: Locale
    date_style: str
    invoice_date: date
    due_date: date | None
    order_date: date  # printed, but not asked for
    vendor_lines: tuple[str, ...]
    tax_id_line: str | None
    customer_lines: tuple[str, ...]
    ship_to: str  # a second company name that is not the customer
    ship_lines: tuple[str, ...]
    customer_number: str  # printed next to the invoice number
    seed: int

    @property
    def rows(self) -> list[dict]:
        return self.truth["line_items"]


def _money(rng: random.Random, low: int, high: int) -> Decimal:
    cents = rng.randrange(low * 100, high * 100 + 1)
    if rng.random() < 0.4:  # many real prices are round
        cents = cents // 50 * 50
    return (Decimal(cents) / 100).quantize(CENT)


def _round(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _company(rng: random.Random, locale: Locale, taken: set[str]) -> str:
    while True:
        head, tail = rng.choice(NAME_HEADS), rng.choice(NAME_TAILS)
        if head not in taken:
            taken.add(head)
            return f"{head} {tail} {rng.choice(locale.suffixes)}"


def _invoice_number(rng: random.Random, year: int) -> str:
    n = rng.randint(1, 99999)
    return rng.choice(
        (
            f"INV-{year}-{n:05d}",
            f"{year}/{n:04d}",
            f"R{n:06d}",
            f"{rng.choice('ABCHKMT')}{rng.choice('ABCHKMT')}-{n:05d}",
            f"{rng.randint(10, 99)}{n:05d}",
        )
    )


def _rows(rng: random.Random) -> list[tuple[str, Decimal, Decimal, Decimal]]:
    count = rng.choices(range(1, MAX_ROWS + 1), weights=(6, 12, 16, 16, 14, 12, 10, 8, 6))[0]
    rows = []
    for description, low, high, hourly in rng.sample(CATALOGUE, count):
        if hourly:
            quantity = Decimal(rng.randrange(2, 49)) / 4
        else:
            quantity = Decimal(rng.choices((1, 2, 3, 4, 5, 6, 8, 10, 12, 20, 50))[0])
        price = _money(rng, low, high)
        rows.append((description, quantity, price, _round(quantity * price)))
    return rows


def sample_record(seed: int) -> Record:
    """Everything about one invoice follows from the seed."""
    rng = random.Random(seed)
    locale = LOCALES[rng.choice(sorted(LOCALES))]
    taken: set[str] = set()
    vendor = _company(rng, locale, taken)
    customer = _company(rng, locale, taken)
    ship_to = _company(rng, locale, taken)

    invoice_date = date(2024, 10, 1) + timedelta(days=rng.randrange(0, 720))
    due_date = None
    if rng.random() < 0.75:
        due_date = invoice_date + timedelta(days=rng.choice((7, 14, 21, 30, 45)))
    order_date = invoice_date - timedelta(days=rng.randint(2, 40))
    tax_id, tax_id_line = locale.tax_id(rng) if rng.random() < 0.75 else (None, None)
    po_number = f"PO-{rng.randint(1000, 999999)}" if rng.random() < 0.5 else None

    rows = _rows(rng)
    subtotal = sum((amount for *_, amount in rows), Decimal("0.00"))
    shipping = _money(rng, 4, 35) if rng.random() < 0.35 else None
    rate = Decimal(rng.choice(locale.tax_rates))
    tax = _round(subtotal * rate / 100)  # shipping is not taxed on these invoices
    total = subtotal + (shipping or Decimal(0)) + tax

    truth = {
        "vendor_name": vendor,
        "vendor_tax_id": tax_id,
        "customer_name": customer,
        "invoice_number": _invoice_number(rng, invoice_date.year),
        "invoice_date": invoice_date.isoformat(),
        "due_date": due_date.isoformat() if due_date else None,
        "po_number": po_number,
        "currency": locale.currency,
        "subtotal": float(subtotal),
        "shipping": float(shipping) if shipping is not None else None,
        "tax_rate": float(rate),
        "tax_amount": float(tax),
        "total": float(total),
        "line_items": [
            {
                "description": description,
                "quantity": float(quantity),
                "unit_price": float(price),
                "amount": float(amount),
            }
            for description, quantity, price, amount in rows
        ],
    }
    return Record(
        truth=truth,
        locale=locale,
        date_style=rng.choice(locale.date_styles),
        invoice_date=invoice_date,
        due_date=due_date,
        order_date=order_date,
        vendor_lines=(locale.street(rng), locale.city(rng)),
        tax_id_line=tax_id_line,
        customer_lines=(locale.street(rng), locale.city(rng)),
        ship_to=ship_to,
        ship_lines=(locale.street(rng), locale.city(rng)),
        customer_number=f"C-{rng.randint(1000, 99999)}",
        seed=seed,
    )
