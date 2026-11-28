"""Turn a clean page into something that looks scanned or photographed.

All randomness comes from the seed. Nothing is cropped: the page only shrinks
inside the frame, so every printed value stays in the picture.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter

JPEG_QUALITY = {"scan": 55, "photo": 60}
Corners = list[tuple[float, float]]


def perspective_coefficients(source: Corners, target: Corners) -> list[float]:
    """Coefficients PIL needs: they map a point in ``target`` back into ``source``."""
    rows, values = [], []
    for (u, v), (x, y) in zip(source, target, strict=True):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        values += [u, v]
    return np.linalg.solve(np.array(rows, float), np.array(values, float)).tolist()


def photo_corners(rng: np.random.Generator, width: int, height: int) -> Corners:
    """Where the page corners land: rotated, tilted and inset from the frame."""
    base = np.array([(0, 0), (width, 0), (width, height), (0, height)], float)
    centre = np.array([width / 2, height / 2])
    angle = np.radians(rng.uniform(-4, 4))
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    moved = (base - centre) @ rotation.T * 0.86 + centre
    moved += rng.uniform(-0.025, 0.025, size=(4, 2)) * (width, height)
    return [(float(x), float(y)) for x, y in moved]


def _noise(image: Image.Image, rng: np.random.Generator, sigma: float) -> Image.Image:
    pixels = np.asarray(image, np.float32)
    grain = rng.normal(0.0, sigma, pixels.shape[:2]).astype(np.float32)
    if pixels.ndim == 3:
        grain = grain[..., None]
    return Image.fromarray(np.clip(pixels + grain, 0, 255).astype(np.uint8))


def scan(page: Image.Image, rng: np.random.Generator) -> Image.Image:
    """Greyscale, slightly crooked, soft and grainy."""
    grey = page.convert("L")
    small = grey.resize((int(grey.width * 0.94), int(grey.height * 0.94)), Image.BICUBIC)
    sheet = Image.new("L", grey.size, 246)
    sheet.paste(small, ((grey.width - small.width) // 2, (grey.height - small.height) // 2))
    sheet = sheet.rotate(float(rng.uniform(-1.5, 1.5)), Image.BICUBIC, fillcolor=246)
    sheet = sheet.filter(ImageFilter.GaussianBlur(0.7))
    return _noise(sheet, rng, 7.0)


def photo(page: Image.Image, rng: np.random.Generator) -> Image.Image:
    """A page lying on a table: perspective, uneven light, blur and sensor noise."""
    width, height = page.size
    source = [(0, 0), (width, 0), (width, height), (0, height)]
    coefficients = perspective_coefficients(source, photo_corners(rng, width, height))
    warped = page.convert("RGBA").transform(
        page.size, Image.PERSPECTIVE, coefficients, Image.BICUBIC, fillcolor=(0, 0, 0, 0)
    )
    table = np.array([rng.integers(50, 140), rng.integers(40, 110), rng.integers(30, 90)])
    background = Image.new("RGB", page.size, tuple(int(c) for c in table))
    background = _noise(background, rng, 9.0)
    background.paste(warped, (0, 0), warped)

    # light falls off along a random direction and has a warm or cool cast
    angle = rng.uniform(0, 2 * np.pi)
    ys, xs = np.mgrid[0:height, 0:width].astype(np.float32)
    ramp = (xs / width - 0.5) * np.cos(angle) + (ys / height - 0.5) * np.sin(angle)
    light = (rng.uniform(0.82, 0.95) + ramp * rng.uniform(0.15, 0.35))[..., None]
    tint = rng.uniform(0.94, 1.04, size=3)
    pixels = np.asarray(background, np.float32) * light * tint
    lit = Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))
    return _noise(lit.filter(ImageFilter.GaussianBlur(0.8)), rng, 5.0)


def degrade(page: Image.Image, variant: str, seed: int) -> Image.Image:
    if variant == "clean":
        return page
    effects = {"scan": scan, "photo": photo}
    if variant not in effects:
        raise ValueError(f"unknown variant: {variant}")
    rng = np.random.default_rng([seed, list(effects).index(variant)])
    return effects[variant](page, rng)
