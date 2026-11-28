"""A page to draw on that remembers where every piece of text went."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont

# DejaVu ships with matplotlib, so every machine draws with the same fonts.
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
FONTS = {
    ("sans", False): "DejaVuSans.ttf",
    ("sans", True): "DejaVuSans-Bold.ttf",
    ("serif", False): "DejaVuSerif.ttf",
    ("serif", True): "DejaVuSerif-Bold.ttf",
    ("mono", False): "DejaVuSansMono.ttf",
    ("mono", True): "DejaVuSansMono-Bold.ttf",
}
BLACK = (20, 20, 20)
GREY = (105, 105, 105)


@lru_cache(maxsize=128)
def load_font(family: str, bold: bool, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FONTS[family, bold]), size)


@dataclass(frozen=True)
class TextBox:
    text: str
    box: tuple[float, float, float, float]
    tag: str | None  # the JSON field this text shows, if any
    size: int


class Canvas:
    def __init__(self, width: int, height: int, family: str = "sans"):
        self.image = Image.new("RGB", (width, height), "white")
        self.draw = ImageDraw.Draw(self.image)
        self.width, self.height, self.family = width, height, family
        self.boxes: list[TextBox] = []

    def text_width(self, text: str, size: int, bold: bool = False) -> float:
        return load_font(self.family, bold, size).getlength(text)

    def text(
        self,
        x: float,
        y: float,
        text: str,
        size: int = 22,
        bold: bool = False,
        align: str = "left",
        colour: tuple[int, int, int] = BLACK,
        tag: str | None = None,
    ) -> float:
        """Draw one line with its top at ``y``; return where it ends horizontally."""
        font = load_font(self.family, bold, size)
        width = font.getlength(text)
        if align == "right":
            x -= width
        elif align == "center":
            x -= width / 2
        self.draw.text((x, y), text, font=font, fill=colour)
        self.boxes.append(TextBox(text, self.draw.textbbox((x, y), text, font=font), tag, size))
        return x + width

    def pair(
        self,
        x: float,
        y: float,
        label: str,
        value: str,
        tag: str | None = None,
        size: int = 22,
        gap: float = 12,
    ) -> None:
        """A grey label followed by its value on one line."""
        end = self.text(x, y, label, size, colour=GREY)
        self.text(end + gap, y, value, size, tag=tag)

    def line(self, x0: float, y0: float, x1: float, y1: float, width: int = 2, colour=GREY):
        self.draw.line((x0, y0, x1, y1), fill=colour, width=width)

    def rect(self, x0: float, y0: float, x1: float, y1: float, fill):
        self.draw.rectangle((x0, y0, x1, y1), fill=fill)

    def problems(self) -> list[str]:
        """Text that leaves the page or runs into other text."""
        found = []
        for i, a in enumerate(self.boxes):
            left, top, right, bottom = a.box
            if left < 0 or top < 0 or right > self.width or bottom > self.height:
                found.append(f"off the page: {a.text!r}")
            for b in self.boxes[i + 1 :]:
                if (
                    min(a.box[2], b.box[2]) - max(a.box[0], b.box[0]) > 1
                    and min(a.box[3], b.box[3]) - max(a.box[1], b.box[1]) > 1
                ):
                    found.append(f"overlap: {a.text!r} and {b.text!r}")
        return found
