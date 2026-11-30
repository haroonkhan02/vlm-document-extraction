import json
from pathlib import Path

import pytest
import yaml
from PIL import Image

from vlmdoc.demo import RIGHT, WRONG, figure, main, pick, table_rows, trim_bottom
from vlmdoc.synth.layouts import render
from vlmdoc.synth.records import sample_record

RECORD = sample_record(5)
TRUTH = RECORD.truth
GOOD = json.dumps(TRUTH)
BAD = json.dumps(dict(TRUTH, customer_name=RECORD.ship_to))
LABELS = [{"id": "a", "truth": TRUTH}, {"id": "b", "truth": TRUTH}]


def replies(*texts):
    return [{"id": i, "variant": "clean", "text": t} for i, t in zip("ab", texts, strict=True)]


def test_first_wrong_document_is_picked():
    assert pick(LABELS, replies(GOOD, BAD)[::-1], ["customer_name"]) == ("b", "clean")
    with pytest.raises(ValueError, match="no reply"):
        pick(LABELS, replies(GOOD, GOOD), ["customer_name"])


def test_cells_are_coloured_by_correctness():
    rows = {cells[0][0]: cells for cells in table_rows(TRUTH, [BAD, "nonsense"])}
    assert [colour for _, colour in rows["customer_name"][2:]] == [WRONG, WRONG]
    assert rows["total"][2][1] == RIGHT and rows["total"][3][1] == WRONG
    count = len(TRUTH["line_items"])
    assert rows["line items"][2] == (f"{count} of {count} right", RIGHT)


def test_figure_holds_page_and_table():
    page = render(RECORD, "classic").image
    image = figure(page, table_rows(TRUTH, [GOOD, BAD]), ["old", "new"])
    trimmed = trim_bottom(page)
    assert trimmed.height <= page.height and trimmed.width == page.width
    assert image.width > 1500 and image.height >= round(640 * trimmed.height / trimmed.width)


def test_blank_paper_is_cut_off():
    page = Image.new("RGB", (100, 400), "white")
    page.paste((0, 0, 0), (10, 20, 50, 40))
    assert trim_bottom(page, margin=5).size == (100, 45)
    assert trim_bottom(Image.new("RGB", (10, 10), "white")).size == (10, 10)


def test_command_writes_the_figure(tmp_path):
    folder = tmp_path / "synth" / "test"
    (folder / "images").mkdir(parents=True)
    render(RECORD, "classic").image.save(folder / "images" / "a.png")
    label = {"id": "a", "truth": TRUTH, "images": {"clean": "images/a.png"}}
    (folder / "labels.jsonl").write_text(json.dumps(label) + "\n")
    for name, text in (("old", BAD), ("new", GOOD)):
        (tmp_path / "runs" / name).mkdir(parents=True)
        row = {"id": "a", "variant": "clean", "text": text}
        (tmp_path / "runs" / name / "synth-test.jsonl").write_text(json.dumps(row) + "\n")
    default = Path(__file__).parents[1] / "configs" / "default.yaml"
    config = yaml.safe_load(default.read_text(encoding="utf-8"))
    config["synth"]["out_dir"] = str(tmp_path / "synth")
    (tmp_path / "config.yaml").write_text(yaml.safe_dump(config))
    out = tmp_path / "demo.png"
    main(
        ["--config", str(tmp_path / "config.yaml"), "--names", "old", "new"]
        + ["--runs-dir", str(tmp_path / "runs"), "--out", str(out)]
    )
    assert out.is_file()
