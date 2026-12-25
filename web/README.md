# PixelDiver Web

A client-side, in-browser rewrite of PixelDiver's full feature set: open an image, resize it, reduce its colors (custom palette or automatic Median Cut/Octree, with optional dithering and perceptual Oklab matching), overlay a grid, see a colour legend, and export the result - all in plain TypeScript, no server and no Python runtime.

This is a sibling to the desktop app, not a replacement for it: both live in this one repository (`src/` for desktop, `web/` for this), sharing the same algorithms re-implemented for the platform each runs on. See `../docs/Decisions.md` for why client-side TypeScript was chosen over running the desktop app's actual Python in-browser (Pyodide).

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

## What's different from the desktop app, and why

- **Project files embed the image.** The desktop app's `.diver` project files store a path to the source image on disk, since the file is expected to still be there later. A browser has no such stable path, so a web project file embeds the image itself as a data URL - a single file that reproduces its result anywhere, which is arguably a nicer property than the desktop format has.
- **Layouts are fixed presets, not freely-dockable panels.** The desktop app's Controls/Original/Processed panels can be dragged, floated, and tabbed arbitrarily (`QDockWidget`). Recreating that exact freeform docking in a browser would mean pulling in a heavy docking library for a feature whose actual value - a handful of sensible arrangements - is fully captured by the four preset layouts, which are implemented here as plain CSS Grid classes.
- **Resize methods are approximated, not pixel-identical.** The Canvas API doesn't expose Pillow's exact Nearest/Bilinear/Bicubic/Lanczos kernels. "Nearest" is exact (smoothing simply disabled); the other three map to increasing `imageSmoothingQuality` levels, which is the closest approximation available without hand-writing resampling kernels.
- **Median Cut and Octree are hand-implemented**, since Pillow's C implementations aren't available in a browser. They follow the same well-known algorithms and give comparable results, but won't be byte-identical to the desktop app's output for the same image.
- **No background thread.** The desktop app moves rendering off the UI thread because CPython's per-pixel dithering loops are slow enough to freeze the window. Plain JavaScript runs the same kind of loop fast enough that, at the 512×512 working-canvas cap, it wasn't worth the added complexity of a Web Worker - a debounced synchronous render is simpler and still feels instant.
