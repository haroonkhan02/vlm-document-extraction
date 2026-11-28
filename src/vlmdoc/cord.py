"""CORD v2 receipts mapped onto the part of the invoice schema they annotate.

CORD labels line items (name, count, unit price, price) and the subtotal, tax and
total. Everything else in the invoice schema has no counterpart and is not scored.
Values are printed Indonesian-receipt strings such as "Rp 60.000" or "2 x".
"""

from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image

from vlmdoc.normalize import parse_number

# our field -> (CORD section, CORD key)
SCALAR_SOURCES = {
    "subtotal": ("sub_total", "subtotal_price"),
    "tax_amount": ("sub_total", "tax_price"),
    "total": ("total", "total_price"),
}
ITEM_SOURCES = {
    "description": "nm",
    "quantity": "cnt",
    "unit_price": "unitprice",
    "amount": "price",
}
SCALAR_FIELDS = dict.fromkeys(SCALAR_SOURCES, "money")


def _entries(value: object) -> list[dict]:
    """CORD writes one entry as a mapping and several as a list."""
    entries = value if isinstance(value, list) else [value]
    return [entry for entry in entries if isinstance(entry, dict)]


def _number(value: object) -> float | None:
    """One number, or None when it cannot be told which was meant.

    A list means the annotator marked the field more than once. If the marks agree
    that is the value; if they differ the field is left unlabelled.
    """
    values = value if isinstance(value, list) else [value]
    parsed = {parse_number(v) for v in values if v is not None}
    if len(parsed) != 1 or None in parsed:
        return None
    return float(parsed.pop())


def _text(value: object) -> str | None:
    if isinstance(value, list):
        value = " ".join(str(v) for v in value)
    return str(value).strip() or None if value is not None else None


def _row(item: dict) -> dict:
    row = {
        field: (_text if field == "description" else _number)(item.get(key))
        for field, key in ITEM_SOURCES.items()
    }
    if row["amount"] is None:
        # some receipts label the line amount only as the item subtotal
        row["amount"] = _number(item.get("itemsubtotal"))
    return row


def sub_items(item: dict) -> list[dict]:
    """Toppings and options listed under an item."""
    return _entries(item.get("sub"))


def convert(gt_parse: dict) -> dict:
    """Truth for one receipt.

    A line item is any printed item with a label of its own, plus any sub-item
    that carries a price: those add to the subtotal like every other line.
    Sub-items without a price (a cooking preference, say) are not rows.
    """
    truth: dict = {}
    for field, (section, key) in SCALAR_SOURCES.items():
        entries = _entries(gt_parse.get(section))
        truth[field] = _number(entries[0].get(key)) if entries else None
    items = []
    for item in _entries(gt_parse.get("menu")):
        items.append(item)
        items += [extra for extra in sub_items(item) if _number(extra.get("price")) is not None]
    rows = [_row(item) for item in items]
    truth["line_items"] = [r for r in rows if any(value is not None for value in r.values())]
    return truth


def unpriced_sub_items(gt_parse: dict) -> int:
    return sum(
        _number(extra.get("price")) is None
        for item in _entries(gt_parse.get("menu"))
        for extra in sub_items(item)
    )


def label_row(doc_id: str, image_bytes: bytes, ground_truth: str, folder: Path) -> dict:
    """Write the original image bytes unchanged and describe them."""
    with Image.open(io.BytesIO(image_bytes)) as image:
        suffix = {"PNG": "png", "JPEG": "jpg"}.get(image.format or "")
        width, height = image.size
    if suffix is None:
        raise ValueError(f"{doc_id}: unexpected image format")
    name = f"images/{doc_id}.{suffix}"
    (folder / name).write_bytes(image_bytes)
    gt_parse = json.loads(ground_truth)["gt_parse"]
    return {
        "id": doc_id,
        "images": {"photo": name},
        "size": [width, height],
        "unpriced_sub_items": unpriced_sub_items(gt_parse),
        "truth": convert(gt_parse),
        "gt_parse": gt_parse,
    }


def write_receipts(rows: list[tuple[bytes, str]], folder: Path, split: str) -> list[dict]:
    """rows are (image bytes, ground-truth JSON string) in dataset order."""
    (folder / "images").mkdir(parents=True, exist_ok=True)
    labels = [
        label_row(f"cord-{split}-{index:04d}", image, truth, folder)
        for index, (image, truth) in enumerate(rows)
    ]
    lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in labels)
    (folder / "labels.jsonl").write_text(lines, encoding="utf-8")
    return labels


def unpack_parquet(path: Path, folder: Path, split: str) -> list[dict]:
    try:
        import pyarrow.parquet as pq
    except ImportError as error:
        raise SystemExit('unpacking needs pyarrow: pip install -e ".[data]"') from error
    table = pq.read_table(path, columns=["image", "ground_truth"])
    rows = [
        (image["bytes"], truth)
        for image, truth in zip(
            table.column("image").to_pylist(),
            table.column("ground_truth").to_pylist(),
            strict=True,
        )
    ]
    return write_receipts(rows, Path(folder), split)
