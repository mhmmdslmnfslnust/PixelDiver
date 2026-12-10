# PixelDiver

PixelDiver is a desktop application for converting images into pixel art.

Originally created to help convert images into artwork that could be recreated with colored pencils on paper, PixelDiver has grown into a general-purpose pixel art conversion tool for artists, hobbyists, and anyone interested in experimenting with image processing.

The application focuses on providing a clean, lightweight workflow while exposing powerful options for resizing, color reduction, dithering, and exporting.

---

## Motivation

Many existing pixelation tools are either overly simplified or designed around a single workflow.

PixelDiver aims to provide a flexible environment where users can experiment with different processing techniques and compare their results without unnecessary complexity.

Whether you're preparing artwork for printing, recreating an image with colored pencils, or simply creating pixel art, PixelDiver is designed to make experimentation straightforward.

---

## Getting Started

### Requirements

* Python 3.10+
* The packages listed in `requirements.txt` (PySide6, Pillow, numpy)

### Installation

```bash
git clone https://github.com/mhmmdslmnfslnust/PixelDiver.git
cd PixelDiver
pip install -r requirements.txt
```

### Running

```bash
python src/main.py
```

You can also open an image directly from the command line, or by dragging
a file onto the PixelDiver window:

```bash
python src/main.py path/to/image.png
```

On Windows, `run_pixeldiver.bat` does the same thing; on macOS/Linux, use
`run_pixeldiver.sh`.

The app's **Help > About PixelDiver** menu has a short walkthrough of the
workflow below if you'd rather learn it from inside the app.

---

## Current Features

* Load common image formats.
* Resize images to custom pixel dimensions, via sliders or direct numeric input.
* Preserve the original aspect ratio.
* Multiple image resizing algorithms.
* Automatic color reduction using:

  * Median Cut
  * Octree
* Reduce images using custom color palettes.
* Load palettes from CSV files.
* Reload palettes without restarting the application.
* Optional Floyd–Steinberg dithering.
* Optional grid overlay for drawing or tracing artwork.
* Pixel-perfect image export with configurable scaling.
* Command-line support for opening images directly.
* Drag-and-drop support for opening images.

---

## Color Reduction

PixelDiver supports two different color reduction workflows.

### Automatic Reduction

Generate an optimized palette directly from the source image using one of the built-in algorithms:

* Median Cut
* Octree

This is useful when you simply want to reduce the number of colors while preserving as much visual information as possible.

### Custom Palettes

Load your own CSV palette to restrict the image to specific colors.

This allows you to:

* create your own palettes,
* edit existing palettes,
* experiment with different color sets,
* match real-world colored pencil collections,
* maintain a consistent visual style across multiple images.

---

## Export

Images can be exported using configurable scaling factors.

Scaling enlarges each pixel into a larger square without introducing additional colors, making the exported image suitable for:

* printing,
* sharing,
* reference artwork,
* pixel-perfect viewing.

---

## Experiment

PixelDiver is designed as a tool for experimentation.

Try different combinations of:

* resize algorithms,
* automatic color reduction methods,
* custom palettes,
* dithering,
* output resolutions,
* export scales,

and compare the results.

Different images often benefit from different processing pipelines, so there is rarely a single "best" configuration.

---

## Grid Overlay

The **Grid Pixel Size** option does **not** control the exported image size.

Instead, it controls the spacing of the optional grid overlay that can be drawn over the processed image.

For example:

* **5 px** → dense, highly visible grid
* **40 px** → wider, less noticeable grid

The final output dimensions are determined by the **Export Scale** selected during export.

---

## Future Ideas

Some ideas currently being explored include:

* Automatic palette generation improvements
* Additional color reduction techniques
* More dithering algorithms
* Better palette management tools
* Improved printing workflow
* Export templates for printable pixel art
* General image quality improvements

These ideas are experimental and may change as the project evolves.

---

## Feedback

Bug reports, feature suggestions, and image comparisons are always welcome.

If you discover an interesting combination of settings or a workflow that produces particularly good results, feel free to share it. PixelDiver is built around experimentation, and community feedback helps shape future improvements.

---

## License

PixelDiver is released under the [MIT License](LICENSE). You're free to use, modify, and redistribute it, including commercially, as long as the original copyright notice is kept.
