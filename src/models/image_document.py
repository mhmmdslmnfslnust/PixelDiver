from PIL import Image


class ImageDocument:
    """
    Stores the current project.

    Future versions will store:
    - original image
    - resized image
    - processed image
    - palette
    - export settings
    """

    def __init__(self):
        self.original = None
        self.processed = None
        self.filename = None
        self.palette_used = None  # models.palette.Palette, set after processing
        self.pre_grid_image = None  # `processed`, without the grid overlay

    def load(self, filename):

        self.filename = filename
        self.original = Image.open(filename)
        self.processed = None
        self.palette_used = None
        self.pre_grid_image = None