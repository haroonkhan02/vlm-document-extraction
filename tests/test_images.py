from PIL import Image

from vlmdoc.images import fit_size, load_image


def test_small_images_keep_their_size():
    assert fit_size(400, 600, 1_000_000) == (400, 600)


def test_large_images_are_scaled_within_the_budget():
    width, height = fit_size(3024, 4096, 1_600_000)
    assert width * height <= 1_600_000
    assert abs(width / height - 3024 / 4096) < 0.01


def test_load_converts_scales_and_turns_upright(tmp_path):
    image = Image.new("L", (200, 100), 128)
    exif = Image.Exif()
    exif[274] = 6  # rotate 90 degrees when displaying
    image.save(tmp_path / "a.jpg", exif=exif)
    loaded = load_image(tmp_path / "a.jpg", 5000)
    assert loaded.mode == "RGB"
    assert loaded.height > loaded.width
    assert loaded.width * loaded.height <= 5000
