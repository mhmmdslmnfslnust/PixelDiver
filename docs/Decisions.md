# PixelDiver Decisions

A short log of notable design decisions and why they were made, kept separate from `Architecture.md` (what the code looks like now) and `Progress.md` (what's been built).

---

## Pure-Python UI, Pillow for image work

PySide6 handles the interface, Pillow handles every pixel operation. Keeping these separate means the processing pipeline (`src/processing/`) has no Qt dependency and could be reused from a CLI or a different UI without changes.

---

## Palettes live in external CSV files, not in code

Custom palettes are loaded from `palettes/*.csv` at runtime instead of being hardcoded. This lets users add, edit, or share palettes (e.g. to match a real colored-pencil set) without touching the source, and the "Reload Palettes" menu action picks up changes without restarting the app.

---

## Live preview is debounced, not synchronous

Every control used to reprocess the full image immediately on change, which made dragging a slider noticeably choppy. The preview now waits ~120ms after the last change before reprocessing, so intermediate slider values are skipped instead of each one triggering a full resize + quantize pass.

---

## Nearest-color quantization is vectorized with numpy

The default (non-dithered) color-reduction path computes every pixel's nearest palette color as a single matrix operation instead of a Python loop with a nested palette scan. This is the main cost in the pipeline for larger palettes, so it's the one path worth optimizing; Floyd–Steinberg dithering is left as a straightforward per-pixel loop since error diffusion is inherently sequential.

---

## 300×300 working-canvas cap

The resize sliders cap at 300px per side. This keeps interactive editing responsive (the full pipeline reruns on nearly every change) and matches the project's focus on small, hand-traceable pixel art rather than large-scale image editing. Final output resolution is controlled separately via the export scale factor.
