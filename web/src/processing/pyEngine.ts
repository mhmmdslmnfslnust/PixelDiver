/**
 * Main-thread handle to the Pyodide worker (public/pyWorker.js): the
 * real desktop processing code, running in the browser, for
 * byte-identical results instead of the JS reimplementation in
 * resizer.ts/autoPalette.ts. Loaded lazily and in the background -
 * nothing here blocks the page from being usable immediately with the
 * fast JS engine; callers check isPyEngineReady() and fall back to the
 * JS path whenever it isn't (not yet loaded, or failed to load).
 */

export interface PyPaletteColor {
  name: string;
  code: string;
  rgb: readonly [number, number, number];
}

export interface PyProcessOptions {
  width: number;
  height: number;
  resizeMethod: string;
  paletteColors: PyPaletteColor[] | null;
  reductionMethod: string;
  colourCount: number;
  ditherMethod: string;
  colorSpace: string;
  showGrid: boolean;
  cellSize: number;
  paletteReduction: boolean;
}

export interface PyProcessResult {
  imageB64: string;
  preGridImageB64: string;
  paletteUsed: PyPaletteColor[] | null;
}

let worker: Worker | null = null;
let ready = false;
let initPromise: Promise<void> | null = null;
let nextRequestId = 1;

const pending = new Map<number, { resolve: (r: PyProcessResult) => void; reject: (e: Error) => void }>();

function handleMessage(event: MessageEvent): void {
  const message = event.data;

  if (message.type === "result") {
    const raw = JSON.parse(message.resultJson);
    const result: PyProcessResult = {
      imageB64: raw.image_b64,
      preGridImageB64: raw.pre_grid_image_b64,
      paletteUsed: raw.palette_used,
    };
    pending.get(message.requestId)?.resolve(result);
    pending.delete(message.requestId);
  } else if (message.type === "error") {
    pending.get(message.requestId)?.reject(new Error(message.message));
    pending.delete(message.requestId);
  }
}

export function isPyEngineReady(): boolean {
  return ready;
}

/** Starts loading the Python engine in the background. Safe to call
 * more than once - later calls just return the same promise. Never
 * throws synchronously; failures only reject the returned promise, so
 * a caller that doesn't await it (the normal case here) never crashes
 * the page over this. */
export function preloadPyEngine(): Promise<void> {
  if (initPromise) return initPromise;

  initPromise = new Promise((resolve, reject) => {
    worker = new Worker(`${import.meta.env.BASE_URL}pyWorker.js`);

    worker.onmessage = (event) => {
      if (event.data.type === "ready") {
        ready = true;
        worker!.onmessage = handleMessage;
        resolve();
      } else if (event.data.type === "init-error") {
        reject(new Error(event.data.message));
      }
    };

    worker.onerror = (event) => reject(new Error(event.message));

    worker.postMessage({ type: "init" });
  });

  return initPromise;
}

export function processViaPython(imageB64: string, options: PyProcessOptions): Promise<PyProcessResult> {
  if (!worker || !ready) {
    return Promise.reject(new Error("Python engine is not ready yet."));
  }

  const requestId = nextRequestId++;

  const optionsJson = JSON.stringify({
    width: options.width,
    height: options.height,
    resize_method: options.resizeMethod,
    palette_colors: options.paletteColors,
    reduction_method: options.reductionMethod,
    colour_count: options.colourCount,
    dither_method: options.ditherMethod,
    color_space: options.colorSpace,
    show_grid: options.showGrid,
    cell_size: options.cellSize,
    palette_reduction: options.paletteReduction,
  });

  return new Promise((resolve, reject) => {
    pending.set(requestId, { resolve, reject });
    worker!.postMessage({ type: "process", requestId, imageB64, optionsJson });
  });
}
