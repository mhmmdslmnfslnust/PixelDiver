# PixelDiver TODO

Ideas and known gaps, roughly ordered by how much they'd matter to users.

## High Priority

- [ ] Color picker for building/editing a custom palette from inside the app
- [ ] Better palette management (rename, duplicate, delete, reorder from the UI)
- [x] Improved color-matching — perceptual (Oklab) matching is now available alongside plain RGB distance

## Medium Priority

- [x] Additional dithering algorithms (ordered/Bayer dithering, Atkinson)
- [x] Palette usage statistics (color legend with per-color pixel counts and percentages, exportable as CSV)
- [ ] Printing support / export templates sized for paper

## Research

- [ ] Automatic palette generation improvements (k-means as an alternative to Median Cut/Octree)
- [ ] Edge-preserving preprocessing before resizing, so fine detail survives aggressive downscaling
- [x] Automated tests for the processing pipeline (resize/quantize/dither/export) — see `tests/`, run with `pytest`
- [ ] macOS/Linux standalone packaging (Windows builds via PyInstaller; see `pixeldiver.spec`)

## Known limitations

- Working canvas is capped at 512x512px, mainly to keep dithered-preview turnaround reasonable (see `Decisions.md`); export scaling is the intended way to reach larger final resolutions.
- Floyd-Steinberg and Atkinson dithering are per-pixel Python loops (error diffusion is inherently sequential) and run in a background thread so the UI stays responsive, but are still noticeably slower than the vectorized non-dithered/ordered-dithered paths on large palettes.
