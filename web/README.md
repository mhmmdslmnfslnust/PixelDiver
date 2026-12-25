# PixelDiver Web

A client-side, in-browser version of PixelDiver's full feature set: open an image, resize it, reduce its colors (custom palette or automatic Median Cut/Octree, with optional dithering and perceptual Oklab matching), overlay a grid, see a colour legend, and export the result.

This is a sibling to the desktop app, not a replacement for it: both live in this one repository (`src/` for desktop, `web/` for this). The page loads instantly on a fast TypeScript reimplementation of the pipeline, then silently loads the desktop app's *actual* Python code in the background (via [Pyodide](https://pyodide.org), a Python runtime compiled to WebAssembly) and switches over to it automatically once it's ready - so results become byte-identical to the desktop app without the first paint ever waiting on a ~10-12MB one-time download. See "The Python engine" below, and `../docs/Decisions.md` for the full rationale.

**[See it in action →](../docs/Demo.md#the-web-app)**

## Running it locally

```
npm install
npm run dev
```

Opens a dev server (with hot reload) at the printed `localhost` URL.

```
npm run build
npm run preview
```

Builds the production bundle into `dist/` and serves it locally, to check the exact thing that will deploy.

## Deploying (free)

This is a fully static site (just `dist/` after `npm run build`) - any static host works. [Vercel](https://vercel.com) is a good free option:

1. Push this repo to GitHub (already done, if you're reading this from the repo).
2. On vercel.com, "Add New Project" → import this repository.
3. Set **Root Directory** to `web`. Vercel auto-detects the Vite framework preset (build command `npm run build`, output directory `dist`) - the included `vercel.json` pins this explicitly so it isn't left to auto-detection.
4. Deploy. Every push to `main` gets its own production deployment at a stable URL, and every branch/PR gets its own preview URL.

No environment variables, database, or backend of any kind are needed - everything (including the bundled palettes) is served as static files.

## The Python engine

`public/pyengine/` holds the actual desktop Python files (`scripts/sync-pyengine.mjs` copies them verbatim from `../src/` before every `dev`/`build`, so there's one source of truth - never hand-edit anything under `public/pyengine/processing/` or `public/pyengine/models/`, it's overwritten on the next run) plus one hand-written file, `engine.py`, a thin wrapper that decodes a base64 PNG, calls the real `ImageProcessor.process`, and encodes the result back to base64 PNG + JSON metadata.

`public/pyWorker.js` runs that engine in a background Worker (so the page's main thread is never blocked while a slow dither loop runs, the same reason the desktop app has `RenderQueue`): it `importScripts()`s Pyodide from a CDN, `loadPackage(["numpy", "Pillow"])`, writes the synced `.py` files into Pyodide's in-memory filesystem, and imports `engine`. It's a plain static file rather than a Vite-bundled module, specifically so `importScripts` (only available to *classic* Workers) behaves identically in `dev` and `build`.

`src/processing/pyEngine.ts` is the main-thread handle: `preloadPyEngine()` starts that Worker loading in the background the moment the app starts (never awaited, so it can't delay anything), and `isPyEngineReady()` tells the renderer in `app.ts` when it's safe to start routing frames through `processViaPython()` instead of the JS pipeline. Until then - and forever, if the download fails or the browser can't run WASM - the JS pipeline keeps working exactly as before.

The grid overlay is always drawn by `gridRenderer.ts`, even when the Python engine is handling everything else: `grid_renderer.py` draws it with one `ImageDraw.rectangle()` call per source pixel in an interpreted Python loop, which is fine on native desktop CPython but, measured directly, took 30+ seconds under Pyodide for a modest working canvas - against a sub-second Canvas `drawImage()` scale plus a few hundred line strokes for the same result in JS. `app.ts`'s `renderViaPython()` always asks the Python engine for the pre-grid image and applies the overlay afterwards in JS, so the color/dithering fidelity is still exact while the grid itself stays fast regardless of which engine is active.

Dithering itself has no such fix: Floyd-Steinberg and Atkinson are inherently sequential (each pixel's error depends on the last), so there's no vectorizing them away, and an interpreted per-pixel Python loop is measurably slower under Pyodide than the same loop in native CPython or in JS. At the working-canvas sizes this app actually encourages (real pixel art tends to live well under 256px wide) this stays well under a second; pushed to the 512×512 cap with dithering enabled it can take several seconds. The status bar says "Processing (exact desktop-match engine)..." for the duration, and nothing else in the UI blocks while it runs.

## What's different from the desktop app, and why

- **Project files embed the image.** The desktop app's `.diver` project files store a path to the source image on disk, since the file is expected to still be there later. A browser has no such stable path, so a web project file embeds the image itself as a data URL - a single file that reproduces its result anywhere, which is arguably a nicer property than the desktop format has.
- **Layouts are fixed presets, not freely-dockable panels.** The desktop app's Controls/Original/Processed panels can be dragged, floated, and tabbed arbitrarily (`QDockWidget`). Recreating that exact freeform docking in a browser would mean pulling in a heavy docking library for a feature whose actual value - a handful of sensible arrangements - is fully captured by the four preset layouts, which are implemented here as plain CSS Grid classes.
- **The JS resize/palette approximations only show up before the Python engine finishes loading.** The Canvas API doesn't expose Pillow's exact resize kernels, and the hand-implemented Median Cut/Octree in `autoPalette.ts` won't be byte-identical to Pillow's. Once `pyWorker.js` is ready (typically a few seconds after the page loads, in the background), every render goes through the real `ImageProcessor.process` instead, and these approximations stop mattering.
