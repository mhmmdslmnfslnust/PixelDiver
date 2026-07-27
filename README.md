# PixelDiver

PixelDiver is a desktop application for converting images into pixel art.

It was originally created to help convert images into a form that could be drawn on paper using colored pencils, but the application is also intended to be useful for anyone interested in creating pixelated digital artwork.

The project focuses on keeping the workflow simple while allowing experimentation with different image processing techniques.

---

## Motivation

Many existing pixelation tools are either too limited or designed for very specific workflows.

The goal of PixelDiver is to provide a lightweight application where users can experiment with:

* Image resizing
* Color reduction
* Custom color palettes
* Dithering
* Pixel-perfect exports

while keeping the interface clean and easy to understand.

---

## Current Features

* Load common image formats.
* Resize images to custom pixel dimensions.
* Maintain the original aspect ratio.
* Multiple resize algorithms.
* Reduce images to custom color palettes.
* Optional Floyd–Steinberg dithering.
* Load palettes from CSV files.
* Reload palettes without restarting the application.
* Pixel-perfect image export with configurable scaling.
* Experimental grid rendering.

---

## Palette Support

PixelDiver loads palettes from CSV files.

This makes it easy to:

* create your own palettes,
* edit existing palettes,
* experiment with different color sets,
* use real colored pencil palettes.

---

## Export

Images can be exported using different scale factors.

Scaling enlarges every pixel into a larger square without introducing new colors, making the exported image suitable for viewing, sharing, or printing.

---

## Experiment!

PixelDiver is intended to be a tool for experimentation.

Try different combinations of:

* resize algorithms,
* palettes,
* dithering,
* output resolutions,

and compare the results yourself.

Different images often benefit from different settings, so there is no single "best" configuration.

---

## Caution

The **Grid Pixel Size** option does **not** control the size of the exported image.

Instead, it controls the thickness (or spacing) of the optional grid overlay.

For example:

* **5 px** → thicker, more visible grid (approximately one grid line every 5 pixels)
* **40 px** → thinner, less noticeable grid (approximately one grid line every 40 pixels)

The actual dimensions of the exported image are controlled by the **Export Scale** option in the Export dialog.

---

## Future Ideas

Some planned ideas include:

* Automatic palette generation
* Improved color matching algorithms
* Additional dithering methods
* Better palette management
* Improved printing workflow
* General image quality improvements

These ideas are experimental and may change as the project evolves.

---

## Feedback

If you find a bug, discover an interesting combination of settings, or have ideas for improving the image quality, feel free to share your findings.

Experimentation and comparison are an important part of the project.
