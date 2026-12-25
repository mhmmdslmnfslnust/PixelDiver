/**
 * Runs the Pyodide engine (see /pyengine/engine.py) on a background
 * thread - the same reason the desktop app moves rendering off its UI
 * thread (background_task.py's RenderQueue): the real dithering loops
 * are slow enough to freeze a tab if run on the main thread.
 *
 * Served as a plain static file (not through Vite's module graph) and
 * loaded as a classic (non-module) Worker, specifically so
 * `importScripts` is available to pull in Pyodide's own loader script
 * exactly the way Pyodide's own docs show, with no dependency on how
 * a bundler happens to package worker scripts in dev vs. a build.
 */

const PYODIDE_VERSION = "0.28.2";
const PYODIDE_INDEX_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;

const PY_FILES = [
  "engine.py",
  "processing/color_convert.py",
  "processing/color_space.py",
  "processing/dither_method.py",
  "processing/reduction_method.py",
  "processing/quantizer.py",
  "processing/resizer.py",
  "processing/auto_palette.py",
  "processing/grid_renderer.py",
  "processing/processor.py",
  "models/palette.py",
];

let engineModule = null;

function ensureDir(pyodide, path) {
  const parts = path.split("/").filter(Boolean);
  let current = "";
  for (const part of parts) {
    current += "/" + part;
    try {
      pyodide.FS.mkdir(current);
    } catch {
      // Already exists - fine.
    }
  }
}

async function setup() {
  importScripts(`${PYODIDE_INDEX_URL}pyodide.js`);

  const pyodide = await loadPyodide({ indexURL: PYODIDE_INDEX_URL });
  await pyodide.loadPackage(["numpy", "Pillow"]);

  const pyengineBaseUrl = new URL("pyengine/", self.location.href);

  for (const file of PY_FILES) {
    const response = await fetch(new URL(file, pyengineBaseUrl));
    const text = await response.text();

    const target = `/pyengine/${file}`;
    ensureDir(pyodide, target.slice(0, target.lastIndexOf("/")));
    pyodide.FS.writeFile(target, text);
  }

  pyodide.runPython("import sys\nif '/pyengine' not in sys.path:\n    sys.path.insert(0, '/pyengine')");
  engineModule = pyodide.runPython("import engine\nengine");
}

self.onmessage = async (event) => {
  const message = event.data;

  if (message.type === "init") {
    try {
      await setup();
      self.postMessage({ type: "ready" });
    } catch (error) {
      self.postMessage({ type: "init-error", message: String(error) });
    }
    return;
  }

  if (message.type === "process") {
    const { requestId, imageB64, optionsJson } = message;
    try {
      if (!engineModule) throw new Error("Engine not initialized.");
      const resultJson = engineModule.process_image_b64(imageB64, optionsJson);
      self.postMessage({ type: "result", requestId, resultJson });
    } catch (error) {
      self.postMessage({ type: "error", requestId, message: String(error) });
    }
  }
};
