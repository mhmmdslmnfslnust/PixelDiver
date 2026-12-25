# PixelDiver — Visual Tour

A quick look at PixelDiver through its main features. See the main [README](../README.md) for installation and a full feature list.

The screenshots below use a simple generated sunset scene as the source image, so the workflow is easy to follow without depending on any particular photo.

---

## The main window

Open an image and you immediately get a live, side-by-side preview: the original on the left, the processed pixel art on the right. Every control panel can be dragged, floated, or resized, so this is just the default starting arrangement — more on that further down.

![The main window with an image loaded, before any processing](screenshots/01-default-view.png)

---

## Palette reduction and dithering

Turn on palette reduction, pick a built-in or custom palette (here it's the included PICO-8 palette), and enable Floyd–Steinberg dithering with perceptual (Oklab) color matching. The preview updates live as you change any setting.

![The same image reduced to the PICO-8 palette with Floyd-Steinberg dithering](screenshots/02-palette-and-dithering.png)

---

## Colour legend

For recreating a result with physical media — colored pencils, cross-stitch thread, beads — the colour legend (`View > Colour Legend`) breaks down exactly how many pixels use each palette color, with the palette's own names and codes, and can be exported as a CSV shopping list.

![The color legend dialog, listing each palette color with its pixel count and percentage](screenshots/03-color-legend.png)

---

## Grid overlay

Turning on the grid overlay draws gridlines around each pixel at a configurable spacing — handy for tracing the result by hand onto paper, canvas, or fabric.

![The processed preview with a grid overlay enabled](screenshots/04-grid-overlay.png)

---

## Suggest Settings

Not sure where to start? `Tools > Suggest Settings` asks what the image is for and how much detail you want, then fills in a starting set of controls with a plain-language explanation for each choice. It's a handful of hand-written rules informed by a quick look at the image — not a trained model — so treat it as a first draft to tweak, not a final answer.

![The Suggest Settings wizard, with a recommendation for a retro game look](screenshots/05-suggest-settings.png)

---

## Rearrangeable layouts

Every panel is dockable: drag it, float it, resize it, or tab it together with another panel. `View > Layout` offers a few starting arrangements for different workflows and screen shapes.

**Controls on Top** — the control groups span the full width, leaving more vertical room for the images on a wide monitor:

![The Controls on Top layout, with control groups arranged horizontally above both images](screenshots/06-layout-controls-on-top.png)

**Compare (Tabbed)** — one image at a time, at full size, switched with tabs — useful for focusing on fine detail in a single image:

![The Compare layout, showing the processed image full-size with tabs to switch to the original](screenshots/07-layout-compare-tabs.png)

---

## Export

`File > Export Image` scales the result up by an exact integer factor before saving — each pixel becomes a crisp NxN block, so prints and shares stay pixel-perfect at any size.

![The export dialog, showing a 16x scale and the resulting final pixel dimensions](screenshots/08-export-dialog.png)

---

## The web app

The same workflow, no install required, at [`web/`](../web/) (see its own [README](../web/README.md) for running it locally or deploying it). It carries the full feature set above - palettes, dithering, grid overlay, colour legend, Suggest Settings - plus its own light/dark theme, and quietly runs the desktop app's actual Python code in the background (via Pyodide) for results that match it exactly, rather than only approximating it.

**Palette reduction and dithering** — the same PICO-8 palette, Floyd-Steinberg dithering, and perceptual (Oklab) matching as above, running in the browser:

![The web app with a sunset image reduced to the PICO-8 palette with Floyd-Steinberg dithering](screenshots/web/01-palette-and-dithering.png)

**Grid overlay**, for tracing the result by hand:

![The web app's processed preview with a grid overlay enabled](screenshots/web/02-grid-overlay.png)

**Colour legend**, listing the exact pixel count and percentage for each palette color used:

![The web app's colour legend dialog](screenshots/web/03-color-legend.png)

**Light theme** — the same workflow, switched with the sun/moon button in the top bar:

![The web app in its light theme](screenshots/web/04-light-theme.png)
