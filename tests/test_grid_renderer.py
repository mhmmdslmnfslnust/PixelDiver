from PIL import Image

from processing.grid_renderer import GridRenderer


def test_grid_scales_up_by_cell_size():

    image = Image.new("RGB", (3, 2), (255, 0, 0))

    result = GridRenderer.render(image, cell_size=10)

    assert result.size == (30, 20)


def test_grid_preserves_pixel_colors():

    image = Image.new("RGB", (2, 1))
    image.putpixel((0, 0), (255, 0, 0))
    image.putpixel((1, 0), (0, 255, 0))

    result = GridRenderer.render(image, cell_size=4)

    # center of each cell should still show the original color
    assert result.getpixel((1, 1)) == (255, 0, 0)
    assert result.getpixel((5, 1)) == (0, 255, 0)
