from PIL import Image

from processing.color_stats import compute_usage


def test_compute_usage_counts_pixels():

    image = Image.new("RGB", (4, 2))
    pixels = image.load()

    # 4 red, 4 black
    for x in range(4):
        pixels[x, 0] = (255, 0, 0)
        pixels[x, 1] = (0, 0, 0)

    usage, total = compute_usage(image)

    assert total == 8
    assert len(usage) == 2
    assert {u.count for u in usage} == {4, 4}


def test_compute_usage_sorts_descending():

    image = Image.new("RGB", (3, 1))
    pixels = image.load()
    pixels[0, 0] = (255, 0, 0)
    pixels[1, 0] = (0, 255, 0)
    pixels[2, 0] = (0, 255, 0)

    usage, total = compute_usage(image)

    assert total == 3
    assert usage[0].rgb == (0, 255, 0)
    assert usage[0].count == 2
    assert usage[1].count == 1


def test_compute_usage_matches_palette_names(sample_palette):

    image = Image.new("RGB", (2, 1))
    image.putpixel((0, 0), (0, 0, 0))     # Black, in sample_palette
    image.putpixel((1, 0), (1, 2, 3))     # not in sample_palette

    usage, _ = compute_usage(image, sample_palette)

    by_rgb = {u.rgb: u for u in usage}

    assert by_rgb[(0, 0, 0)].name == "Black"
    assert by_rgb[(0, 0, 0)].code == "BLK"
    assert by_rgb[(1, 2, 3)].name is None
    assert by_rgb[(1, 2, 3)].code is None
