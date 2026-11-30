"""``vlmdoc-demo``: one invoice beside what two runs read from it.

The document is picked by a fixed rule, not by hand: the first one, by id and
variant, where the first run gets one of the ``--focus`` fields wrong.

    vlmdoc-demo --names 4b-rules-held 4b-slots-held --titles "Old prompt" "New prompt"
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from vlmdoc.config import load_config
from vlmdoc.evaluate import score_reply
from vlmdoc.generate import load_labels
from vlmdoc.runner import read_replies, set_folder
from vlmdoc.schema import SCALAR_FIELDS, parse_reply
from vlmdoc.score import ROW, compare
from vlmdoc.synth.canvas import load_font

PAGE_WIDTH = 640
COLUMNS = (170, 270, 270, 270)  # field, truth, first run, second run
ROW_HEIGHT = 40
MARGIN = 24
INK = (25, 25, 25)
GREY = (110, 114, 120)
RIGHT = (214, 240, 220)
WRONG = (250, 214, 214)


def pick(
    labels: Sequence[Mapping], replies: Sequence[Mapping], focus: Sequence[str]
) -> tuple[str, str]:
    """(id, variant) of the first reply with an error in one of the focus fields."""
    truth = {label["id"]: label["truth"] for label in labels}
    for reply in sorted(replies, key=lambda r: (r["id"], r["variant"])):
        data = parse_reply(reply["text"]).data or {}
        for name in focus:
            expected = truth[reply["id"]].get(name)
            counts = compare(SCALAR_FIELDS[name], expected, data.get(name), False)
            if counts.fp or counts.fn:
                return reply["id"], reply["variant"]
    raise ValueError(f"no reply gets any of {list(focus)} wrong")


def _shown(value: object) -> str:
    return "–" if value is None else str(value)


def table_rows(truth: Mapping, texts: Sequence[str]) -> list[list[tuple[str, tuple | None]]]:
    """One row per field: (text, background colour) cells."""
    data = [parse_reply(text).data or {} for text in texts]
    rows = []
    for name, kind in SCALAR_FIELDS.items():
        cells = [(name, None), (_shown(truth.get(name)), None)]
        for document in data:
            counts = compare(kind, truth.get(name), document.get(name), False)
            colour = WRONG if counts.fp or counts.fn else RIGHT
            cells.append((_shown(document.get(name)), colour))
        rows.append(cells)
    total = len(truth["line_items"])
    cells = [("line items", None), (f"{total} rows", None)]
    for text in texts:
        counts = score_reply(truth, text, "invoice")[0].fields[ROW]
        colour = RIGHT if not (counts.fp or counts.fn) else WRONG
        cells.append((f"{counts.tp} of {total} right", colour))
    return [*rows, cells]


def _fit(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> str:
    if draw.textlength(text, font=font) <= width:
        return text
    while text and draw.textlength(text + "…", font=font) > width:
        text = text[:-1]
    return text + "…"


def trim_bottom(page: Image.Image, margin: int = 60) -> Image.Image:
    """Cut blank paper below the last printed line. Photos have no white edge to cut."""
    box = ImageOps.invert(page.convert("L")).point(lambda v: 255 if v > 24 else 0).getbbox()
    bottom = page.height if box is None else min(page.height, box[3] + margin)
    return page.crop((0, 0, page.width, bottom))


def figure(page: Image.Image, rows: list, titles: Sequence[str]) -> Image.Image:
    page = trim_bottom(page)
    height = round(PAGE_WIDTH * page.height / page.width)
    columns = COLUMNS[: 2 + len(titles)]
    width = MARGIN * 3 + PAGE_WIDTH + sum(columns)
    canvas = Image.new(
        "RGB", (width, max(height, ROW_HEIGHT * (len(rows) + 1)) + 2 * MARGIN), "white"
    )
    canvas.paste(page.resize((PAGE_WIDTH, height), Image.Resampling.LANCZOS), (MARGIN, MARGIN))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([MARGIN, MARGIN, MARGIN + PAGE_WIDTH, MARGIN + height], outline=GREY)
    bold, plain = load_font("sans", True, 18), load_font("sans", False, 17)
    left = MARGIN * 2 + PAGE_WIDTH
    x = left
    for title, column in zip(("Field", "On the page", *titles), columns, strict=True):
        draw.text((x + 8, MARGIN + 9), title, font=bold, fill=INK)
        x += column
    for number, cells in enumerate(rows, 1):
        y = MARGIN + number * ROW_HEIGHT
        x = left
        draw.line([left, y, left + sum(columns), y], fill=(225, 227, 230))
        for (text, colour), column in zip(cells, columns, strict=True):
            if colour:
                draw.rectangle([x + 2, y + 3, x + column - 2, y + ROW_HEIGHT - 3], fill=colour)
            draw.text((x + 8, y + 10), _fit(draw, text, plain, column - 16), font=plain, fill=INK)
            x += column
    return canvas


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--names", nargs=2, required=True)
    parser.add_argument("--titles", nargs=2, default=None)
    parser.add_argument("--set", default="synth:test", dest="set_name")
    parser.add_argument("--runs-dir", default="reports/runs")
    parser.add_argument("--focus", nargs="+", default=["customer_name", "po_number"])
    parser.add_argument("--out", default="assets/demo.png")
    args = parser.parse_args(argv)
    config = load_config(args.config)
    folder = set_folder(config, args.set_name)
    labels = load_labels(folder)
    file_name = f"{args.set_name.replace(':', '-')}.jsonl"
    runs = []
    for name in args.names:
        replies = read_replies(Path(args.runs_dir) / name / file_name)
        if not replies:
            raise FileNotFoundError(f"no replies for {name}")
        runs.append({(r["id"], r["variant"]): r for r in replies})
    shared = [runs[0][key] for key in runs[0] if key in runs[1]]
    doc_id, variant = pick(labels, shared, args.focus)
    label = next(row for row in labels if row["id"] == doc_id)
    with Image.open(folder / label["images"][variant]) as opened:
        page = opened.convert("RGB")
    rows = table_rows(label["truth"], [run[doc_id, variant]["text"] for run in runs])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    figure(page, rows, args.titles or args.names).save(out, optimize=True)
    print(f"{out}: {doc_id}, {variant}")


if __name__ == "__main__":
    main()
