import json
from pathlib import Path

import pytest
import yaml

from vlmdoc.check import adds_up, ambiguous_date, blind_guess, main
from vlmdoc.config import parse_config
from vlmdoc.cord import write_receipts
from vlmdoc.generate import generate_split
from vlmdoc.sheet import contact_sheet
from vlmdoc.synth.records import sample_record

DEFAULT = Path(__file__).parents[1] / "configs" / "default.yaml"


def test_arithmetic_check_notices_a_wrong_total():
    truth = sample_record(5).truth
    assert adds_up(truth)
    assert not adds_up({**truth, "total": truth["total"] + 0.01})


@pytest.mark.parametrize(
    ("style", "day", "expected"),
    [
        ("us_numeric", "2026-03-05", True),
        ("uk_numeric", "2026-03-25", False),
        ("uk_numeric", "2026-04-04", False),
        ("dotted", "2026-03-05", False),
    ],
)
def test_ambiguous_dates(style, day, expected):
    assert ambiguous_date({"date_style": style, "truth": {"invoice_date": day}}) is expected


def test_blind_guess_uses_the_most_common_values():
    labels = [{"truth": {"currency": c, "tax_rate": 19}} for c in ("EUR", "EUR", "USD")]
    assert blind_guess(labels) == {"line_items": [], "currency": "EUR", "tax_rate": 19}


def test_contact_sheet_has_one_cell_per_layout_and_variant():
    sheet = contact_sheet([(1, "classic"), (2, "letter")], ("clean", "scan"), thumb_width=100)
    assert sheet.width == 12 + 2 * 112
    assert sheet.height > 2 * 100
    with pytest.raises(ValueError):
        contact_sheet([], ("clean",))


@pytest.fixture
def small_project(tmp_path):
    raw = yaml.safe_load(DEFAULT.read_text(encoding="utf-8"))
    raw["synth"]["out_dir"] = str(tmp_path / "synth")
    raw["synth"]["splits"]["dev"]["count"] = 3
    raw["synth"]["splits"]["test"]["count"] = 4
    raw["cord"]["out_dir"] = str(tmp_path / "cord")
    config = parse_config(raw)
    for name in config.synth.splits:
        generate_split(name, config.synth, Path(config.synth.out_dir))
    receipt = {
        "menu": {"nm": "TEA", "cnt": "1", "price": "5.000"},
        "sub_total": {"subtotal_price": "5.000"},
        "total": {"total_price": "5.500"},
    }
    image = Path(config.synth.out_dir) / "dev" / "images" / "dev-0000_clean.png"
    for name in config.cord.files:
        rows = [(image.read_bytes(), json.dumps({"gt_parse": receipt}))]
        write_receipts(rows, Path(config.cord.out_dir) / name, name)
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def test_report(small_project, tmp_path):
    reports, sheet = tmp_path / "reports", tmp_path / "assets" / "samples.jpg"
    arguments = ["--config", str(small_project), "--reports", str(reports), "--sheet", str(sheet)]
    main(arguments)
    report = json.loads((reports / "data_check.json").read_text())
    test = report["synthetic"]["test"]
    assert test["documents"] == 4 and test["totals_add_up"] == 4
    assert test["scorer"]["oracle_f1"] == 1.0 and test["scorer"]["empty_recall"] == 0.0
    assert report["cord"]["test"]["rows_sum_to_subtotal"] == {"matching": 1, "checked": 1}
    assert "CORD v2 receipts" in (reports / "data_check.md").read_text()
    assert sheet.is_file()


def test_stale_receipt_labels_are_refused(small_project, tmp_path):
    labels = tmp_path / "cord" / "test" / "labels.jsonl"
    row = json.loads(labels.read_text())
    row["truth"]["total"] += 1
    labels.write_text(json.dumps(row) + "\n")
    with pytest.raises(SystemExit, match="vlmdoc-download"):
        main(["--config", str(small_project), "--reports", str(tmp_path)])


def test_stale_labels_are_refused(small_project, tmp_path):
    labels = tmp_path / "synth" / "dev" / "labels.jsonl"
    rows = [json.loads(line) for line in labels.read_text().splitlines()]
    rows[0]["truth"]["total"] += 1
    labels.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(SystemExit, match="vlmdoc-generate"):
        main(["--config", str(small_project), "--reports", str(tmp_path)])
