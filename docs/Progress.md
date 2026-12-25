# PixelDiver Progress

## Current Status

Core application is functional.

Users can open an image, resize it, reduce it to a selected color palette, optionally apply Floyd–Steinberg dithering, preview the result, and export a pixel-perfect enlarged image.

---

# Completed Phases

## Phase 1 — Project Setup

* Created project structure.
* Set up PySide6 application.
* Created main window.

Status: Complete

---

## Phase 2 — Image Loading

* Open image dialog.
* Image loading with Pillow.
* Original image preview.

Status: Complete

---

## Phase 3 — Resize Controls

* Width slider.
* Height slider.
* Aspect ratio lock.
* Live resizing controls.

Status: Complete

---

## Phase 4 — Resize Pipeline

Implemented image resizing.

Supported methods:

* Nearest
* Bilinear
* Bicubic
* Lanczos

Live preview updates after changes.

Status: Complete

---

## Phase 5 — Processing Pipeline

Created processing pipeline.

Image processing separated from the user interface.

Status: Complete

---

## Phase 6 — Palette Quantization

Implemented nearest-color quantization.

Added palette-based color reduction.

Status: Complete

---

## Phase 7 — Floyd–Steinberg Dithering

Implemented optional Floyd–Steinberg dithering.

Users can enable or disable dithering.

Status: Complete

---

## Phase 8 — CSV Palette Support

Implemented external palette loading.

Features:

* Multiple CSV palettes
* Palette manager
* Reload palettes without restarting

Status: Complete

---

## Phase 9 — Grid Rendering

Implemented experimental grid rendering.

Current implementation is functional but considered experimental and may be redesigned in the future.

Status: Complete

---

## Phase 10 — Image Export

Implemented image exporting.

Status: Complete

---

## Phase 11 — Scaled Export

Added export dialog.

Features:

* User-selectable export scale
* Pixel-perfect nearest-neighbor enlargement

Status: Complete

---

## Phase 12 — Palette Refactoring

Refactored palette system.

Implemented:

* Palette model
* PaletteColor model
* Palette menu
* Reload palettes command

Status: Complete

---

# Current Features

* Open images
* Live preview
* Resize using multiple interpolation methods
* Aspect ratio lock
* Palette selection
* CSV palette loading
* Optional Floyd–Steinberg dithering
* Pixel-perfect export scaling
* Reload palettes
* Experimental grid rendering

---

# Planned Improvements

These ideas have been discussed but are not yet implemented.

High Priority

* Automatic palette extraction from images
* Numeric width and height input alongside sliders
* Improved color matching algorithms
* Better palette management

Medium Priority

* Additional dithering algorithms
* Color picker
* Palette usage statistics
* Printing improvements

Research

* Image quality improvements before quantization
* Edge-preserving preprocessing
* Automatic palette generation techniques

---

# Project Philosophy

PixelDiver is intended to remain a focused application.

The primary goal is to create high-quality pixelated images using custom color palettes while keeping the interface simple and approachable.

Advanced functionality should be added through dialogs and modular components instead of increasing complexity in the main window.
