class ColorSpace:
    """
    Which space nearest-color distance is measured in.

    RGB is plain Euclidean distance in sRGB - fast, and fine for most
    images. Oklab converts to a perceptually uniform space first, which
    tends to pick visually closer colors for saturated/dark tones where
    raw RGB distance diverges from how the difference actually looks.
    """

    RGB = "RGB (fast)"

    OKLAB = "Oklab (perceptual)"

    ALL = (RGB, OKLAB)
