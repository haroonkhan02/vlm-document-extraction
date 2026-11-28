"""A contact sheet showing one synthetic document per layout in every variant."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from vlmdoc.synth.canvas import load_font
from vlmdoc.synth.degrade import degrade
from vlmdoc.synth.layouts import render
from vlmdoc.synth.records import sample_record

LABEL_HEIGHT = 34
GAP = 12


def contact_sheet(
    examples: list[tuple[int, str]], variants: tuple[str, ...], thumb_width: int = 300
) -> Image.Image:
    """Rows are variants, columns are the (seed, layout) examples."""
    if not examples or not variants:
        raise ValueError("a contact sheet needs at least one example and one variant")
    pages = [(layout, seed, render(sample_record(seed), layout).image) for seed, layout in examples]
    height = round(thumb_width * pages[0][2].height / pages[0][2].width)
    sheet = Image.new(
        "RGB",
        (
            GAP + len(pages) * (thumb_width + GAP),
            GAP + len(variants) * (height + LABEL_HEIGHT + GAP),
        ),
        (200, 203, 208),
    )
    draw = ImageDraw.Draw(sheet)
    font = load_font("sans", True, 17)
    for column, (layout, seed, page) in enumerate(pages):
        x = GAP + column * (thumb_width + GAP)
        for row, variant in enumerate(variants):
            y = GAP + row * (height + LABEL_HEIGHT + GAP)
            draw.text((x, y + 6), f"{layout} / {variant}", font=font, fill=(25, 25, 25))
            thumb = degrade(page, variant, seed).convert("RGB")
            sheet.paste(thumb.resize((thumb_width, height), Image.LANCZOS), (x, y + LABEL_HEIGHT))
    return sheet


def save_sheet(
    path: str | Path, examples: list[tuple[int, str]], variants: tuple[str, ...]
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    contact_sheet(examples, variants).save(path, quality=85)
