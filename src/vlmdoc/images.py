"""Load a document image the same way for every backend."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageOps


def fit_size(width: int, height: int, max_pixels: int) -> tuple[int, int]:
    """The size after scaling down to at most ``max_pixels``; never scales up."""
    if width * height <= max_pixels:
        return width, height
    scale = math.sqrt(max_pixels / (width * height))
    return max(1, int(width * scale)), max(1, int(height * scale))


def load_image(path: str | Path, max_pixels: int) -> Image.Image:
    """RGB, upright according to the EXIF tag, and within the pixel budget."""
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
    size = fit_size(*image.size, max_pixels)
    if size != image.size:
        image = image.resize(size, Image.Resampling.LANCZOS)
    return image
