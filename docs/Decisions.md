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

The default (non-dithered) color-reduction path computes every pixel's nearest palette color as a single matrix operation instead of a Python loop with a nested palette scan. This is the main cost in the pipeline for larger palettes, so it's the one path worth optimizing; Floyd–Steinberg and Atkinson dithering are left as per-pixel loops since error diffusion is inherently sequential.

---

## Working-canvas cap: 512×512, not 300×300

The resize sliders originally capped at 300px per side, reasoned as "keeps interactive editing responsive." That reasoning stopped being quite true once rendering moved to a background thread (see the render-queue decision below) — the UI no longer freezes during a slow render regardless of canvas size. What the cap is actually protecting against now is *turnaround time*: Floyd–Steinberg/Atkinson dithering is a sequential per-pixel loop, and benchmarking showed it scales roughly with pixel count squared (256-color palette: ~3s at 300×300, ~12s at 500×500, ~65s at 1000×1000). 512 was picked to keep the worst case in the "a few seconds, status bar says so" range instead of "watch a progress indicator for a minute," while still raising the ceiling noticeably for users who want more detail (larger color-by-number charts, bigger cross-stitch patterns) than 300px allowed. Final output resolution beyond this is still controlled separately via the export scale factor, which enlarges pixels without re-running the pipeline.

---

## Oklab lookups pick numpy vs. plain Python by palette size

Adding Oklab as an alternative color space to plain RGB meant every per-pixel nearest-color lookup now runs an Oklab conversion first. Doing that conversion with numpy for a single pixel at a time was *slower* than the old RGB path, because numpy's per-call overhead dominates at that scale — the opposite of the win vectorization gives on a whole image at once. Benchmarking across palette sizes found numpy only starts winning past roughly 24 colors, so `_palette_lookup`/`_nearest_in_space` in `quantizer.py` dispatch to a pure-Python scalar Oklab conversion below that threshold and a numpy broadcast above it. Worst case (256-color Floyd–Steinberg) dropped from ~15s to ~5s on a 300×300 image after this fix.

---

## Rendering runs on a single persistent background thread, not one thread per job

Dithered/large-palette renders are slow enough to freeze the UI if run on the main thread, so they're dispatched to a worker. The first attempt spun up a new `QThread` per render and tore it down via `deleteLater` when done; this segfaulted under rapid, overlapping dispatch (e.g. a debounce timer firing while a previous render's teardown was still in flight). The fix was `RenderQueue`: one `QThread` created once and kept alive for the app's lifetime, with jobs and results passed across it via Qt signals instead of creating/destroying thread objects. No thread lifecycle churn, no segfault.

---

## Asset and palette paths resolve relative to the running app, not the current directory

`assets/icon.png` and `palettes/*.csv` used to be looked up as bare relative paths, which only worked when launched from the project root. This breaks for a packaged executable run from an arbitrary folder. `app_paths.py` now resolves bundled assets against the PyInstaller extraction directory (`sys._MEIPASS` under `--onefile`, falling back to the project root in dev) and resolves the palettes folder against the directory holding the running executable (or the project root in dev) — so a packaged build still lets users drop their own CSVs in next to the `.exe` without rebuilding.

---

## Dockable panels instead of a fixed layout

The window started as one hardcoded arrangement: a sidebar, then two images side by side. That's a reasonable default, but it's only one point in a design space that real workflows don't all fit — a portrait photo wants the two images stacked, not squeezed side by side into tall thin rectangles; a wide monitor has width to spare that a narrow vertical sidebar wastes; someone comparing fine detail wants one image at a time, full size, not half-width. Rather than guess at a single "best" layout, Controls/Original/Processed became `QDockWidget`s, which Qt already knows how to drag, float, resize, and tab — the same underlying mechanism Unity's and Blender's panel systems use. `View > Layout` then offers four hand-picked starting arrangements instead of asking everyone to build their own from scratch, and `View > Reset Layout` is the undo button for when free-form dragging makes a mess (Nielsen's "user control and freedom": every non-default state needs a visible way back out).

The "Controls on Top" preset specifically needed the controls panel itself to reflow, not just move: a single long vertical list of sliders docked at the top of the window would just be a tall strip spanning the full width, wasting exactly the space the preset is supposed to save. The controls were regrouped into four `QGroupBox` sections (Resize / Colour Reduction / Dithering / Grid) inside one `QBoxLayout`, whose *direction* (top-to-bottom vs. left-to-right) is switched per preset with `setDirection()` — the same widgets just flow a different way, rather than needing to be rebuilt or reparented.

---

## Suggest Settings is rule-based, not a trained model

The ask behind this feature was real: a new user has no way to know that, say, Floyd–Steinberg dithering makes an image harder to hand-trace, or that a 256-colour target is pointless on a 12-colour logo, without already knowing what the app's settings do. The honest options were (a) train something on labelled "image → good settings" pairs, or (b) encode the handful of judgment calls an experienced user already makes, as explicit rules. (a) needs a dataset that doesn't exist and couldn't be fabricated without lying about what the feature does; "good settings" is also genuinely subjective, so there's no single ground truth to fit even if data existed. (b) is what `settings_advisor.py` does: a short, explicit decision structure over a plain-language "what's this for?" answer (physical craft / retro game / flat illustration / general pixel art) plus two cheap, synchronous image measurements (unique colour count, edge density). It is deliberately presented as a guess to tweak, not an authority — every suggestion comes with a one-line reason, and nothing it picks is hidden or irreversible. If it turns out to recommend badly in practice, the fix is editing a rule in one file, not retraining a model.

---

## `main_window.py` split into focused modules, not kept as one file

`main_window.py` had grown to over 1500 lines doing four largely unrelated jobs: building and maintaining every control widget, arranging the dock panels, orchestrating background renders, and handling menus/file I/O. That mixing made small, safe changes risky — touching the Oklab checkbox's enabled state meant scrolling past render dispatch and project save/load to find it. Three pieces were pulled out, each with a single clear job:

- `processing/color_convert.py` — the Oklab colour-space math (`rgb_to_oklab`, `rgb_to_oklab_scalar`), split out of `quantizer.py` because converting a colour between spaces and deciding which palette colour is "nearest" are different concerns, and the former is reusable (e.g. by a future colour-legend or palette-preview feature) independent of quantization. Two methods that no longer had any caller (`nearest_color`, `color_distance`) were removed in the same pass rather than migrated — dead code doesn't earn a new home.
- `ui/controls_panel.py` — every setting widget (`ControlsPanel`), the aspect-ratio/enable-disable cascades that used to live as loose `MainWindow` methods, and `get_values()`/`set_values()` so project save/load, Suggest Settings, and render dispatch each stopped separately enumerating the same twelve widgets by hand. It reports outward with one `changed` signal; `MainWindow` no longer wires ten individual widget signals itself.
- `ui/dock_layout.py` — `DockLayoutManager`, which owns the three `QDockWidget`s and the four layout presets' arrangement logic. `MainWindow` still decides *when* a layout change happens (menu actions, settings persistence) but no longer *how* docks get placed.

What stayed in `MainWindow` on purpose: menu construction, drag-and-drop, project save/load, and render-dispatch orchestration. These are legitimately the top-level controller's job — gluing the other pieces together — rather than a sign the split didn't go far enough. The alternative (e.g. a separate "project controller" class) would trade one coordinating file for two, without actually making either easier to reason about.

---

## The web app's UI is a client-side TypeScript rewrite, not Python-in-browser

`src/processing/` is already Qt-free (see "Pure-Python UI, Pillow for image work" above), which made running the actual desktop code in a browser via Pyodide look tempting for the *whole* app. It was rejected for the UI layer specifically: Pyodide doesn't help there at all, since none of the Qt widgets run in a browser regardless - a UI rewrite in TypeScript is unavoidable either way. A straight TypeScript rewrite of the processing algorithms too, using the Canvas API for pixel access, meant the result could ship as an ordinary static site immediately, with no WASM runtime to download before the page did anything useful. `web/README.md` lists the resulting approximations (resize kernels, Median Cut/Octree, no freeform docking).

(An earlier version of this decision additionally rejected Pyodide for the *processing* code itself, citing a "30MB+" download - that estimate was wrong on closer research; see the next entry for the corrected number and the follow-up decision once full byte-for-byte parity was requested.)

## The web app also runs the real Python engine, in the background, for exact parity

The TypeScript rewrite above is a reimplementation, not a port, so a few outputs (resize kernels, Median Cut/Octree) are close but not byte-identical to the desktop app's. Asked to close that gap if possible without hurting page load, the fix was to add Pyodide after all - not as a replacement for the TypeScript engine, but running next to it:

- `web/public/pyengine/` holds the actual `src/processing/*.py` and `src/models/palette.py` files, copied verbatim by `web/scripts/sync-pyengine.mjs` (an npm `predev`/`prebuild` hook) so there's exactly one source of truth for them - never two copies to keep in sync by hand. `engine.py` is the one hand-written file in that folder: a thin base64-PNG-in/base64-PNG-out wrapper around `ImageProcessor.process`, needed only because a Worker message is JSON/strings, not a Pillow `Image`.
- A corrected size check (Pyodide core + stdlib ~6-7MB, numpy ~2-3MB, Pillow's official Pyodide wheel ~1-2MB) put the one-time download at roughly 10-12MB, not the 30MB+ once assumed - browser-cached after the first visit.
- Critically, this download is never on the page's critical path: `web/src/processing/pyEngine.ts`'s `preloadPyEngine()` starts it in the background the instant the app loads, while the already-working TypeScript engine keeps rendering normally. `app.ts`'s render dispatch checks `isPyEngineReady()` on every frame and switches to `processViaPython()` transparently the moment it's true - with a render-generation guard so a slow in-flight Python call can't clobber a newer result if the user changes a setting again before it resolves (the same race `main_window.py`'s `_render_generation` guards against on desktop). If the WASM download ever fails, or the browser can't run it, the app simply never switches and keeps using the TypeScript engine - there's no hard dependency on Pyodide succeeding.
- The Worker (`web/public/pyWorker.js`) is a hand-written plain static file, not bundled through Vite, specifically so `importScripts()` (which only classic, non-module Workers have) behaves identically in `vite dev` and `vite build` instead of depending on how each happens to package a `?worker` module.
- The grid overlay is deliberately never drawn by the Python side, even when it's handling everything else. `grid_renderer.py` draws it with one `ImageDraw.rectangle()` call per source pixel - fine on native CPython, but measured directly at 30+ seconds under Pyodide for a modest working canvas, since an interpreted per-pixel loop is far slower in WASM than the same loop natively. `gridRenderer.ts`'s Canvas-based version (one scaled `drawImage()` plus a handful of line strokes) draws the identical result in under a second, so `app.ts` always asks the Python engine for the pre-grid buffer and applies the overlay in JS afterwards - full color/dithering fidelity, without the overlay's own cost. Dithering has no equivalent fix (Floyd-Steinberg/Atkinson are inherently sequential, so there's nothing to vectorize), but stays fast enough in practice at the working-canvas sizes this app's own pixel-art workflow encourages.
