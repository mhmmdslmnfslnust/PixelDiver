/**
 * Top-level controller: wires the controls panel, image viewers,
 * dialogs, and layout manager together, and owns file I/O (open
 * image, drag-drop, palettes, project save/load, export) and render
 * dispatch. Mirrors main_window.py's role.
 */

import { ColorSpace } from "../processing/colorSpace";
import { computeUsage } from "../processing/colorStats";
import { renderGrid } from "../processing/gridRenderer";
import { loadBundledPalettes, loadPaletteFromFile, type Palette } from "../processing/palette";
import { isPyEngineReady, preloadPyEngine, processViaPython } from "../processing/pyEngine";
import { parseProject, serializeProject, downloadFile, type ProjectState } from "../processing/project";
import { processImage, type ProcessResult } from "../processing/processor";
import type { RgbaBuffer } from "../processing/quantizer";
import { ReductionMethod } from "../processing/reductionMethod";
import { ControlsPanel, type ControlValues } from "./controlsPanel";
import { ExportDialog } from "./exportDialog";
import { ImageViewer } from "./imageViewer";
import { ALL_LAYOUTS, LayoutManager, type LayoutValue } from "./layoutManager";
import { LegendDialog } from "./legendDialog";
import { SuggestSettingsDialog } from "./suggestSettingsDialog";
import { initTheme, toggleTheme } from "./themeManager";

const MAX_LEGEND_COLORS = 512;
const PREVIEW_DEBOUNCE_MS = 120;

const ABOUT_HTML = `
  <p>Turn any photo into pixel art, with a workflow built for both digital
  pixel art and real-world recreation (colored pencils, beads, etc.).</p>
  <p><b>1. Open an image</b> &mdash; use Open Image, or drag an image file onto the window.</p>
  <p><b>2. Resize</b> &mdash; set the output size (lock the aspect ratio to resize
  proportionally), and choose a resize algorithm.</p>
  <p><b>3. Reduce colors</b> &mdash; enable palette reduction, then either pick a custom
  palette (bundled, or add your own CSV with Name,Code,R,G,B columns) or let an automatic
  method (Median Cut / Octree) pick colors for you. Perceptual (Oklab) matching picks
  visually closer colors than plain RGB distance.</p>
  <p><b>4. Optional extras</b> &mdash; dithering adds texture; the grid overlay draws
  gridlines around each pixel, handy for tracing the result by hand.</p>
  <p><b>5. Colour Legend</b> &mdash; lists every color used, with a pixel count for each.</p>
  <p><b>6. Export</b> &mdash; scales the result up before downloading a PNG.</p>
  <p><b>Layout</b> &mdash; four preset arrangements of the Controls/Original/Processed
  panels, picked from the Layout dropdown.</p>
  <p><b>Project files</b> &mdash; Save Project downloads a single file with every setting
  <i>and</i> the image itself embedded, so re-opening it anywhere reproduces the result -
  unlike the desktop app, a browser can't keep a stable reference to a file on disk.</p>
  <p><b>Not sure where to start?</b> &mdash; Suggest Settings asks what the image is for and
  fills in a starting point based on a quick look at it.</p>
`;

function readFileAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

function loadImageFromDataUrl(dataUrl: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("Could not decode this image."));
    img.src = dataUrl;
  });
}

function el<T extends HTMLElement>(id: string): T {
  const found = document.getElementById(id);
  if (!found) throw new Error(`Missing #${id}`);
  return found as T;
}

function toRgbaBuffer(canvas: HTMLCanvasElement): RgbaBuffer {
  const ctx = canvas.getContext("2d")!;
  return { data: ctx.getImageData(0, 0, canvas.width, canvas.height).data, width: canvas.width, height: canvas.height };
}

function decodeBase64PngToBuffer(base64: string): Promise<RgbaBuffer> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = img.naturalWidth;
      canvas.height = img.naturalHeight;
      const ctx = canvas.getContext("2d")!;
      ctx.drawImage(img, 0, 0);
      const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
      resolve({ data, width: canvas.width, height: canvas.height });
    };
    img.onerror = () => reject(new Error("Could not decode the Python engine's result image."));
    img.src = `data:image/png;base64,${base64}`;
  });
}

export class App {
  private readonly controls = new ControlsPanel();
  private readonly originalViewer = new ImageViewer(el("original-canvas"), el("original-panel").querySelector(".canvas-scroll")!);
  private readonly processedViewer = new ImageViewer(el("processed-canvas"), el("processed-panel").querySelector(".canvas-scroll")!);
  private readonly layoutManager = new LayoutManager(el("layout-root"), el("controls-panel"));
  private readonly legendDialog = new LegendDialog();
  private readonly statusBar = el("status-bar");

  private palettes = new Map<string, Palette>();

  private sourceImage: HTMLImageElement | null = null;
  private sourceDataUrl = "";
  private sourceName = "";
  private sourceWidth = 0;
  private sourceHeight = 0;

  private lastResult: ProcessResult | null = null;
  private renderTimer: number | undefined;
  private renderGeneration = 0;

  async init(): Promise<void> {
    initTheme();
    el("theme-toggle-btn").addEventListener("click", () => toggleTheme());

    this.populateLayoutSelect();

    const bundled = await loadBundledPalettes();
    for (const p of bundled) this.palettes.set(p.name, p);
    this.refreshPaletteDropdown();

    this.controls.onChange(() => this.scheduleRender());
    this.wireTopBar();
    this.wireDialogCloseButtons();
    this.wireDragAndDrop();
    this.wirePanelTabs();

    this.setStatus("Ready - open an image to begin (Open Image, or drag a file in)");

    // Loads the real Python engine in the background for exact
    // desktop-identical results. Never blocks the page: the fast JS
    // engine above is already fully usable, and renderNow() switches
    // to this transparently once (and only if) it becomes ready.
    preloadPyEngine()
      .then(() => this.scheduleRender())
      .catch(() => {
        /* Stays on the JS engine - already fully functional. */
      });
  }

  //////////////////////////////////////////////////////////////////
  // Top bar
  //////////////////////////////////////////////////////////////////

  private wireTopBar(): void {
    const openInput = el<HTMLInputElement>("open-image-input");
    el("open-image-btn").addEventListener("click", () => openInput.click());
    openInput.addEventListener("change", () => {
      const file = openInput.files?.[0];
      if (file) void this.openImageFile(file);
      openInput.value = "";
    });

    el("export-btn").addEventListener("click", () => this.exportImage());

    el("save-project-btn").addEventListener("click", () => this.saveProject());

    const loadProjectInput = el<HTMLInputElement>("load-project-input");
    el("load-project-btn").addEventListener("click", () => loadProjectInput.click());
    loadProjectInput.addEventListener("change", () => {
      const file = loadProjectInput.files?.[0];
      if (file) void this.loadProjectFile(file);
      loadProjectInput.value = "";
    });

    const loadPaletteInput = el<HTMLInputElement>("load-palette-input");
    el("load-palette-btn").addEventListener("click", () => loadPaletteInput.click());
    loadPaletteInput.addEventListener("change", () => {
      const file = loadPaletteInput.files?.[0];
      if (file) void this.loadPaletteFile(file);
      loadPaletteInput.value = "";
    });

    el("legend-btn").addEventListener("click", () => this.showLegend());
    el("suggest-btn").addEventListener("click", () => this.showSuggestSettings());

    el("about-btn").addEventListener("click", () => {
      el("about-body").innerHTML = ABOUT_HTML;
      (el("about-dialog") as HTMLDialogElement).showModal();
    });
  }

  private wireDialogCloseButtons(): void {
    for (const button of document.querySelectorAll<HTMLElement>("[data-close]")) {
      const dialogId = button.dataset.close!;
      button.addEventListener("click", () => (el(dialogId) as HTMLDialogElement).close());
    }
  }

  private populateLayoutSelect(): void {
    const select = el<HTMLSelectElement>("layout-select");
    select.replaceChildren(...ALL_LAYOUTS.map((name) => new Option(name, name)));

    const restored = this.layoutManager.restore();
    select.value = restored;

    select.addEventListener("change", () => this.layoutManager.apply(select.value as LayoutValue));
  }

  private wirePanelTabs(): void {
    const buttons = document.querySelectorAll<HTMLButtonElement>(".panel-tab-btn");
    for (const button of buttons) {
      button.addEventListener("click", () => {
        buttons.forEach((b) => b.classList.toggle("active", b === button));
        this.layoutManager.showTab(button.dataset.panel as "original" | "processed");
      });
    }
  }

  //////////////////////////////////////////////////////////////////
  // Drag and drop
  //////////////////////////////////////////////////////////////////

  private wireDragAndDrop(): void {
    const overlay = el("drop-overlay");
    let dragDepth = 0;

    window.addEventListener("dragenter", (event) => {
      event.preventDefault();
      dragDepth++;
      overlay.classList.add("visible");
    });

    window.addEventListener("dragover", (event) => event.preventDefault());

    window.addEventListener("dragleave", (event) => {
      event.preventDefault();
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) overlay.classList.remove("visible");
    });

    window.addEventListener("drop", (event) => {
      event.preventDefault();
      dragDepth = 0;
      overlay.classList.remove("visible");

      const file = event.dataTransfer?.files?.[0];
      if (file) void this.openImageFile(file);
    });
  }

  //////////////////////////////////////////////////////////////////
  // Opening images
  //////////////////////////////////////////////////////////////////

  private async openImageFile(file: File): Promise<void> {
    let dataUrl: string;
    let img: HTMLImageElement;

    try {
      dataUrl = await readFileAsDataUrl(file);
      img = await loadImageFromDataUrl(dataUrl);
    } catch (error) {
      alert(`PixelDiver could not open this file:\n\n${file.name}\n\n(${error})`);
      return;
    }

    this.sourceImage = img;
    this.sourceDataUrl = dataUrl;
    this.sourceName = file.name;
    this.sourceWidth = img.naturalWidth;
    this.sourceHeight = img.naturalHeight;
    this.controls.aspectRatio = this.sourceWidth / this.sourceHeight;

    el("original-empty").style.display = "none";
    this.originalViewer.setSource(img, this.sourceWidth, this.sourceHeight);

    const [width, height] = this.controls.fitToCanvas(this.sourceWidth, this.sourceHeight);
    this.controls.setDimensions(width, height);
    this.renderNow();

    this.setStatus(`Loaded: ${file.name} (${this.sourceWidth} x ${this.sourceHeight})`);
  }

  //////////////////////////////////////////////////////////////////
  // Palettes
  //////////////////////////////////////////////////////////////////

  private async loadPaletteFile(file: File): Promise<void> {
    try {
      const palette = await loadPaletteFromFile(file);
      this.palettes.set(palette.name, palette);
      this.refreshPaletteDropdown();
      this.setStatus(`Palette added: ${palette.name}`);
    } catch (error) {
      alert(`Could not read this palette CSV:\n\n${file.name}\n\n(${error})`);
    }
  }

  private refreshPaletteDropdown(): void {
    this.controls.setAvailablePalettes([...this.palettes.keys()].sort());
  }

  //////////////////////////////////////////////////////////////////
  // Preview rendering
  //////////////////////////////////////////////////////////////////

  private scheduleRender(): void {
    window.clearTimeout(this.renderTimer);
    this.renderTimer = window.setTimeout(() => void this.renderNow(), PREVIEW_DEBOUNCE_MS);
  }

  private async renderNow(): Promise<void> {
    if (!this.sourceImage) return;

    const generation = ++this.renderGeneration;
    const values = this.controls.getValues();
    const usePython = isPyEngineReady();

    this.setStatus(usePython ? "Processing (exact desktop-match engine)..." : "Processing...");

    let result: ProcessResult;
    try {
      result = usePython ? await this.renderViaPython(values) : this.renderViaJs(values);
    } catch (error) {
      if (generation === this.renderGeneration) this.setStatus(`Could not update preview: ${error}`);
      return;
    }

    // A newer render started (settings changed again) while this one
    // was in flight - its result is stale, so it's dropped.
    if (generation !== this.renderGeneration) return;

    this.lastResult = result;

    const canvas = document.createElement("canvas");
    canvas.width = result.buffer.width;
    canvas.height = result.buffer.height;
    canvas
      .getContext("2d")!
      .putImageData(new ImageData(new Uint8ClampedArray(result.buffer.data), result.buffer.width, result.buffer.height), 0, 0);

    this.processedViewer.setSource(canvas, result.buffer.width, result.buffer.height);

    this.setStatus("");
  }

  private renderViaJs(values: ControlValues): ProcessResult {
    const palette = values.paletteReduction && values.paletteName ? (this.palettes.get(values.paletteName) ?? null) : null;
    const colorSpace = values.perceptualMatching ? ColorSpace.OKLAB : ColorSpace.RGB;

    return processImage(this.sourceImage!, this.sourceWidth, this.sourceHeight, {
      width: values.width,
      height: values.height,
      resizeMethod: values.resizeMethod,
      palette,
      reductionMethod: values.reductionMethod,
      colourCount: values.colourCount,
      ditherMethod: values.ditherMethod,
      colorSpace,
      showGrid: values.showGrid,
      cellSize: values.cellSize,
      paletteReduction: values.paletteReduction,
    });
  }

  /** Same pipeline, but run by the real Python/Pillow code via Pyodide
   * (public/pyWorker.js), for byte-identical results with the desktop
   * app instead of the JS reimplementation's approximations (resize
   * kernels, Median Cut/Octree). Only called once isPyEngineReady(). */
  private async renderViaPython(values: ControlValues): Promise<ProcessResult> {
    const sourceCanvas = document.createElement("canvas");
    sourceCanvas.width = this.sourceWidth;
    sourceCanvas.height = this.sourceHeight;
    sourceCanvas.getContext("2d")!.drawImage(this.sourceImage!, 0, 0);
    const imageB64 = sourceCanvas.toDataURL("image/png").split(",")[1];

    const useCustomPalette = values.paletteReduction && values.reductionMethod === ReductionMethod.CUSTOM_PALETTE && values.paletteName;
    const paletteColors = useCustomPalette
      ? (this.palettes.get(values.paletteName)?.colors.map((c) => ({ name: c.name, code: c.code, rgb: c.rgb })) ?? null)
      : null;

    // The grid overlay is always requested as off here, even if the
    // user has it enabled: Pillow's grid_renderer.py draws it with one
    // rectangle per source pixel in an interpreted Python loop, which
    // scales fine on desktop CPython but is minutes-slow under Pyodide
    // for anything past a tiny canvas. gridRenderer.ts draws the same
    // overlay with a single scaled drawImage() + a handful of line
    // strokes, so it's applied here afterwards instead - same pixels,
    // without the cost.
    const pyResult = await processViaPython(imageB64, {
      width: values.width,
      height: values.height,
      resizeMethod: values.resizeMethod,
      paletteColors,
      reductionMethod: values.reductionMethod,
      colourCount: values.colourCount,
      ditherMethod: values.ditherMethod,
      colorSpace: values.perceptualMatching ? ColorSpace.OKLAB : ColorSpace.RGB,
      showGrid: false,
      cellSize: values.cellSize,
      paletteReduction: values.paletteReduction,
    });

    const preGridBuffer = await decodeBase64PngToBuffer(pyResult.imageB64);
    const buffer = values.showGrid ? toRgbaBuffer(renderGrid(preGridBuffer, values.cellSize)) : preGridBuffer;

    const paletteUsed: Palette | null = pyResult.paletteUsed
      ? {
          name: values.paletteName || `Automatic (${values.colourCount})`,
          colors: pyResult.paletteUsed.map((c, i) => ({ id: i + 1, name: c.name, code: c.code, rgb: c.rgb })),
        }
      : null;

    return { buffer, preGridBuffer, paletteUsed };
  }

  //////////////////////////////////////////////////////////////////
  // Colour legend
  //////////////////////////////////////////////////////////////////

  private showLegend(): void {
    if (!this.lastResult) {
      this.setStatus("Nothing to analyze yet - open an image first.");
      return;
    }

    const { usage, total } = computeUsage(this.lastResult.preGridBuffer, this.lastResult.paletteUsed);

    if (usage.length > MAX_LEGEND_COLORS) {
      alert(
        `This image currently uses ${usage.length} distinct colours, which is too many for a useful legend. ` +
          "Enable palette reduction first to bring the color count down.",
      );
      return;
    }

    this.legendDialog.show(usage, total);
  }

  //////////////////////////////////////////////////////////////////
  // Suggest Settings
  //////////////////////////////////////////////////////////////////

  private showSuggestSettings(): void {
    if (!this.sourceImage) {
      this.setStatus("Open an image first, then use Suggest Settings.");
      return;
    }

    const dialog = new SuggestSettingsDialog(this.sourceImage, this.sourceWidth, this.sourceHeight, [...this.palettes.keys()]);

    dialog.show((settings) => {
      this.controls.setValues({
        width: settings.width,
        height: settings.height,
        resizeMethod: settings.resizeMethod,
        paletteReduction: settings.paletteReduction,
        reductionMethod: settings.reductionMethod,
        paletteName: settings.paletteName,
        colourCount: settings.colourCount,
        perceptualMatching: settings.perceptualMatching,
        ditherMethod: settings.ditherMethod,
        showGrid: settings.showGrid,
      });
      this.setStatus("Suggested settings applied.");
    });
  }

  //////////////////////////////////////////////////////////////////
  // Project save/load
  //////////////////////////////////////////////////////////////////

  private saveProject(): void {
    if (!this.sourceDataUrl) {
      this.setStatus("Open an image before saving a project.");
      return;
    }

    const state: ProjectState = { imageDataUrl: this.sourceDataUrl, imageName: this.sourceName, ...this.controls.getValues() };

    downloadFile("project.diver.json", serializeProject(state));
    this.setStatus("Project saved: project.diver.json");
  }

  private async loadProjectFile(file: File): Promise<void> {
    let state: ProjectState;

    try {
      state = parseProject(await file.text());
    } catch (error) {
      alert(`Could not load the project:\n\n${file.name}\n\n(${error})`);
      return;
    }

    let img: HTMLImageElement;
    try {
      img = await loadImageFromDataUrl(state.imageDataUrl);
    } catch (error) {
      alert(`This project's embedded image could not be decoded.\n\n(${error})`);
      return;
    }

    this.sourceImage = img;
    this.sourceDataUrl = state.imageDataUrl;
    this.sourceName = state.imageName;
    this.sourceWidth = img.naturalWidth;
    this.sourceHeight = img.naturalHeight;
    this.controls.aspectRatio = this.sourceWidth / this.sourceHeight;

    el("original-empty").style.display = "none";
    this.originalViewer.setSource(img, this.sourceWidth, this.sourceHeight);

    this.controls.setValues(state);

    this.setStatus(`Project loaded: ${file.name}`);
  }

  //////////////////////////////////////////////////////////////////
  // Export
  //////////////////////////////////////////////////////////////////

  private exportImage(): void {
    if (!this.lastResult) {
      this.setStatus("Nothing to export yet - open an image first.");
      return;
    }

    const { width, height, data } = this.lastResult.buffer;
    const dialog = new ExportDialog(width, height);

    dialog.show((scale) => {
      const source = document.createElement("canvas");
      source.width = width;
      source.height = height;
      source.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(data), width, height), 0, 0);

      const canvas = document.createElement("canvas");
      canvas.width = width * scale;
      canvas.height = height * scale;

      const ctx = canvas.getContext("2d")!;
      ctx.imageSmoothingEnabled = false;
      ctx.drawImage(source, 0, 0, canvas.width, canvas.height);

      canvas.toBlob((blob) => {
        if (!blob) return;
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "output.png";
        a.click();
        URL.revokeObjectURL(url);
        this.setStatus(`Exported: output.png (${canvas.width} x ${canvas.height})`);
      }, "image/png");
    });
  }

  //////////////////////////////////////////////////////////////////

  private setStatus(message: string): void {
    this.statusBar.textContent = message;
  }
}
