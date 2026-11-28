import io
import json

import pytest
from PIL import Image

from vlmdoc.cord import (
    SCALAR_FIELDS,
    convert,
    label_row,
    unpack_parquet,
    unpriced_sub_items,
    write_receipts,
)
from vlmdoc.generate import load_labels
from vlmdoc.schema import ITEM_FIELDS
from vlmdoc.score import score_document

# hand-written in the shape of CORD's gt_parse
RECEIPT = {
    "menu": [
        {"nm": "ICED TEA", "cnt": "2 x", "unitprice": "@12.000", "price": "24.000"},
        {"nm": "FRIED RICE", "cnt": "x1", "price": "45,000.00", "sub": {"nm": "EGG"}},
    ],
    "sub_total": {"subtotal_price": ["69.000", "69.000"], "tax_price": ["6.900", "0"]},
    "total": {"total_price": "Rp. 75.900", "cashprice": "100.000"},
}


def png(size=(40, 60)):
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, "PNG")
    return buffer.getvalue()


def test_values_are_read_from_printed_strings():
    truth = convert(RECEIPT)
    assert truth["subtotal"] == 69000.0  # marked twice, same value
    assert truth["tax_amount"] is None  # two different marks: not guessed
    assert truth["total"] == 75900.0
    assert truth["line_items"][0] == {
        "description": "ICED TEA",
        "quantity": 2.0,
        "unit_price": 12000.0,
        "amount": 24000.0,
    }
    assert truth["line_items"][1]["amount"] == 45000.0
    assert truth["line_items"][1]["unit_price"] is None
    assert len(truth["line_items"]) == 2 and unpriced_sub_items(RECEIPT) == 1


def test_priced_sub_items_are_rows_and_item_subtotal_fills_the_amount():
    receipt = {
        "menu": {
            "nm": "TEA",
            "itemsubtotal": "24.000",
            "sub": [{"nm": "JELLY", "price": "4.000"}, {"nm": "NO ICE"}],
        }
    }
    truth = convert(receipt)
    assert [(r["description"], r["amount"]) for r in truth["line_items"]] == [
        ("TEA", 24000.0),
        ("JELLY", 4000.0),
    ]
    assert unpriced_sub_items(receipt) == 1


def test_single_entries_and_missing_sections():
    truth = convert({"menu": {"nm": "COFFEE", "price": "-"}, "total": {}})
    assert truth["subtotal"] is None and truth["total"] is None
    assert truth["line_items"] == [
        {"description": "COFFEE", "quantity": None, "unit_price": None, "amount": None}
    ]
    assert convert({})["line_items"] == []
    assert convert({"menu": {"vatyn": "Y"}})["line_items"] == []


def test_scoring_a_receipt_ignores_unlabelled_fields():
    truth = convert(RECEIPT)
    guess = json.loads(json.dumps(truth))
    guess.update(tax_amount=6900, vendor_name="Warung", currency="IDR")
    guess["line_items"][1]["unit_price"] = 45000
    score = score_document(truth, guess, SCALAR_FIELDS, ITEM_FIELDS, ignore_unannotated=True)
    assert score.exact


def test_receipts_are_written_with_original_bytes(tmp_path):
    ground_truth = json.dumps({"gt_parse": RECEIPT})
    image = png()
    labels = write_receipts([(image, ground_truth)], tmp_path / "test", "test")
    assert load_labels(tmp_path / "test") == labels
    row = labels[0]
    assert row["id"] == "cord-test-0000" and row["size"] == [40, 60]
    assert (tmp_path / "test" / row["images"]["photo"]).read_bytes() == image


def test_unexpected_image_format(tmp_path):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4)).save(buffer, "BMP")
    with pytest.raises(ValueError, match="unexpected image format"):
        label_row("x", buffer.getvalue(), json.dumps({"gt_parse": {}}), tmp_path)


def test_unpacking_a_parquet_file(tmp_path):
    pa = pytest.importorskip("pyarrow")  # only in the "data" extra
    import pyarrow.parquet as pq

    table = pa.table(
        {
            "image": [{"bytes": png(), "path": None}],
            "ground_truth": [json.dumps({"gt_parse": RECEIPT})],
        }
    )
    pq.write_table(table, tmp_path / "test.parquet")
    labels = unpack_parquet(tmp_path / "test.parquet", tmp_path / "out", "test")
    assert labels[0]["truth"] == convert(RECEIPT)
