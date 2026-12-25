from PIL import Image

from export.image_exporter import ImageExporter


def test_export_at_1x_keeps_size(tmp_path):

    image = Image.new("RGB", (5, 5), (10, 20, 30))
    path = tmp_path / "out.png"

    ImageExporter.save(image, str(path), scale=1)

    saved = Image.open(path)
    assert saved.size == (5, 5)


def test_export_scales_up_with_nearest_neighbor(tmp_path):

    image = Image.new("RGB", (2, 2))
    image.putpixel((0, 0), (255, 0, 0))
    image.putpixel((1, 0), (0, 255, 0))
    image.putpixel((0, 1), (0, 0, 255))
    image.putpixel((1, 1), (255, 255, 0))

    path = tmp_path / "out.png"
    ImageExporter.save(image, str(path), scale=4)

    saved = Image.open(path)
    assert saved.size == (8, 8)

    # Each original pixel should now be a crisp 4x4 block, not blended.
    assert saved.getpixel((0, 0)) == (255, 0, 0)
    assert saved.getpixel((3, 3)) == (255, 0, 0)
    assert saved.getpixel((4, 0)) == (0, 255, 0)
    assert saved.getpixel((0, 4)) == (0, 0, 255)


def test_export_none_image_is_a_no_op(tmp_path):

    path = tmp_path / "should_not_exist.png"

    ImageExporter.save(None, str(path), scale=1)

    assert not path.exists()
