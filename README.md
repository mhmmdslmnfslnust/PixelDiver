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

### Windows standalone build

If you don't want to install Python, grab the packaged `PixelDiver.exe` build
(see [Packaging](#packaging) below for how it's produced) — no dependencies
required. Drop extra palette CSVs into the `palettes` folder next to the
`.exe` to make them show up in the app.

---

## Current Features

* Load common image formats; open via file dialog, command line, or drag-and-drop.
* Resize images to custom pixel dimensions, via sliders or direct numeric input, with aspect ratio preserved.
* Multiple image resizing algorithms.
* Automatic color reduction using Median Cut or Octree.
* Reduce images using custom color palettes, loaded from CSV files and editable without restarting the app.
* Several built-in palettes (Game Boy, PICO-8, grayscale, and more) alongside your own.
* Multiple dithering algorithms: Floyd–Steinberg, Atkinson, and ordered (Bayer 2x2/4x4).
* Perceptual (Oklab) color matching as an alternative to plain RGB distance, for results closer to human color perception.
* Color usage legend: a breakdown of how many pixels use each palette color, with CSV export — handy for physical media with a limited supply of each color.
* Optional grid overlay for drawing or tracing artwork.
* Pixel-perfect image export with configurable scaling, run in the background so the UI stays responsive.
* Zoom and pan on both the original and processed image previews.
* Save and reopen a project (`.diver` file) to pick up exactly where you left off: image, dimensions, palette, dithering, and grid settings.
* Window size and last-used folders/palette remembered between sessions.
* Keyboard shortcuts for the common actions (see the Help menu).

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

* A color picker for building/editing a custom palette from inside the app
* Better palette management tools (rename, duplicate, delete, reorder from the UI)
* Improved printing workflow and export templates for printable pixel art
* k-means as an alternative automatic palette generation algorithm
* General image quality improvements

See `docs/TODO.md` for the fuller, prioritized list.

These ideas are experimental and may change as the project evolves.

---

## Testing

PixelDiver has a pytest suite covering the image-processing pipeline (resizing, quantization, dithering, color stats, project save/load, export). A GitHub Actions workflow runs it on every push and pull request.

```bash
pip install -r requirements-dev.txt
python -m pytest
```

---

## Packaging

A standalone Windows build is produced with [PyInstaller](https://pyinstaller.org/):

```bash
pip install pyinstaller
pyinstaller --clean pixeldiver.spec
python scripts/collect_dist.py
```

This produces `dist/PixelDiver.exe` plus an editable `dist/palettes/` folder, ready to zip up and share — no Python installation required to run it.

---

## Feedback

Bug reports, feature suggestions, and image comparisons are always welcome.

If you discover an interesting combination of settings or a workflow that produces particularly good results, feel free to share it. PixelDiver is built around experimentation, and community feedback helps shape future improvements.

---

## License

PixelDiver is released under the [MIT License](LICENSE). You're free to use, modify, and redistribute it, including commercially, as long as the original copyright notice is kept.
