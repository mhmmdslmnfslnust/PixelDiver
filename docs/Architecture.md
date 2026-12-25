# PixelDiver Architecture

## Overview

PixelDiver is a desktop application written in Python using PySide6. Its purpose is to convert images into pixelated versions using custom color palettes and export them at larger scales for digital viewing or printing.

The project is organized into independent modules so that image loading, processing, exporting, and the user interface remain separated.

---

# Folder Structure

```
src/

main.py
    Application entry point.

ui/
    User interface components.

models/
    Data models.

services/
    Loading images from disk.

processing/
    Image processing pipeline.

export/
    Export processed images.

resources/
    Future application resources.

utils/
    General utilities.
```

---

# Processing Pipeline

```
Image
   │
   ▼
ImageLoader
   │
   ▼
ImageDocument
   │
   ▼
ImageResizer
   │
   ▼
ColorQuantizer
   │
   ▼
(Optional)
Floyd–Steinberg Dithering
   │
   ▼
Grid Renderer (optional)
   │
   ▼
ImageExporter
```

Each stage performs one responsibility only.

---

# Modules

## main.py

Starts the application and creates the main window.

---

## ui/

Contains all user interface classes.

### main_window.py

Main application window - the top-level controller that wires the other `ui/` pieces together.

Responsibilities:

* Open/drag-drop images, save/load project files, export images
* Build the menu bar
* Dispatch background renders (debounced control changes -> `ImageProcessor`)
* Own the `PaletteManager` and populate `ControlsPanel` with available palettes

It deliberately does *not* build control widgets or arrange dock panels itself - see `controls_panel.py` and `dock_layout.py`.

---

### controls_panel.py

Every image-processing setting as one self-contained `ControlsPanel` widget (Resize / Colour Reduction / Dithering / Grid group boxes).

Responsibilities:

* Build and lay out every setting widget
* Keep its own widgets internally consistent (aspect-ratio cascading, enable/disable rules)
* Report outward with a single `changed` signal, plus `get_values()`/`set_values()` so callers don't enumerate widgets by hand

---

### dock_layout.py

`DockLayoutManager` owns the three dockable panels (Controls, Original Image, Processed Preview) and the layout presets defined in `layout.py`.

Responsibilities:

* Create the `QDockWidget`s
* Arrange them into each named preset

---

### image_viewer.py

Displays images.

Responsibilities:

* Show original image
* Show processed preview
* Maintain aspect ratio while resizing

---

### export_dialog.py

Dialog used before exporting.

Responsibilities:

* Select export scale
* Can be extended with future export options

---

## models/

Contains application data.

### image_document.py

Stores the currently opened image and processed image.

Acts as the application's working document.

---

### palette.py

Defines the palette model.

Contains:

* Palette
* PaletteColor

These represent loaded palettes independently of the CSV files.

---

## services/

### image_loader.py

Loads images from disk using Pillow.

---

## processing/

Contains the complete image processing engine.

### resizer.py

Resizes images using different interpolation methods.

Supported:

* Nearest
* Bilinear
* Bicubic
* Lanczos

---

### quantizer.py

Reduces image colors: nearest-color matching, ordered/Bayer dithering, Floyd-Steinberg, and Atkinson. Colour-space conversion is handled by `color_convert.py`, not here.

---

### color_convert.py

Converts colors between RGB and Oklab (a perceptually-uniform color space), both as a single-pixel scalar function (used inside per-pixel dithering loops, where numpy's per-call overhead costs more than it saves) and a vectorized numpy batch function (used for whole-image nearest-color lookups).

---

### palette.py

Loads palette CSV files and converts them into Palette objects.

Provides:

* Palette discovery
* Palette loading
* RGB extraction

---

### processor.py

Coordinates the processing pipeline.

Responsibilities:

* Resize image
* Quantize colors
* Apply dithering
* Return processed image

---

### grid_renderer.py

Creates optional grid overlays for exported images.

Currently experimental.

---

## export/

### image_exporter.py

Exports processed images.

Supports:

* Pixel-perfect scaling using nearest-neighbor
* PNG and JPEG export

---

# Current Design Principles

* One responsibility per module.
* Image processing is independent of the UI.
* Palettes are loaded from CSV files.
* Exporting is independent from processing.
* New algorithms should be added without changing the user interface.
* The application should remain simple and focused rather than becoming a full image editor.

---

# Future Extension Points

The current architecture allows future additions without major restructuring.

Possible future modules include:

* Automatic palette extraction
* Palette manager
* Additional dithering algorithms
* Better color-distance algorithms
* Printing support
* Project files (.diver)
* Additional export formats
* Color statistics

```
```
