# PixelDiver TODO

Ideas and known gaps, roughly ordered by how much they'd matter to users.

## High Priority

- [ ] Color picker for building/editing a custom palette from inside the app
- [ ] Better palette management (rename, duplicate, delete, reorder from the UI)
- [ ] Improved color-matching (current nearest-color match is plain Euclidean RGB distance; perceptual distance, e.g. in Lab space, would match human color perception better)

## Medium Priority

- [ ] Additional dithering algorithms (ordered/Bayer dithering, Atkinson)
- [ ] Palette usage statistics (how many pixels used each color - useful for physical media with a limited supply of each color)
- [ ] Printing support / export templates sized for paper

## Research

- [ ] Automatic palette generation improvements (k-means as an alternative to Median Cut/Octree)
- [ ] Edge-preserving preprocessing before resizing, so fine detail survives aggressive downscaling
- [ ] Automated tests for the processing pipeline (resize/quantize/dither/export), currently untested

## Known limitations

- Working canvas is capped at 300x300px for interactive responsiveness (see `Decisions.md`); export scaling is the intended way to reach larger final resolutions.
- Floyd-Steinberg dithering is a plain per-pixel Python loop and is noticeably slower than the (vectorized) non-dithered path on larger images/palettes.
