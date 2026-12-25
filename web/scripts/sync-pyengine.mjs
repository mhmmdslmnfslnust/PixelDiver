// Copies the exact desktop processing modules the Pyodide engine needs
// into public/pyengine/, so the Python actually running in the browser
// is byte-for-byte the same source as the desktop app - one algorithm
// implementation, not two kept in sync by hand. Run automatically
// before `dev`/`build` (see package.json's pre* scripts).

import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repoSrc = join(here, "..", "..", "src");
const target = join(here, "..", "public", "pyengine");

const files = [
  ["processing/color_convert.py", "processing/color_convert.py"],
  ["processing/color_space.py", "processing/color_space.py"],
  ["processing/dither_method.py", "processing/dither_method.py"],
  ["processing/reduction_method.py", "processing/reduction_method.py"],
  ["processing/quantizer.py", "processing/quantizer.py"],
  ["processing/resizer.py", "processing/resizer.py"],
  ["processing/auto_palette.py", "processing/auto_palette.py"],
  ["processing/grid_renderer.py", "processing/grid_renderer.py"],
  ["processing/processor.py", "processing/processor.py"],
  ["models/palette.py", "models/palette.py"],
];

for (const [from, to] of files) {
  const destination = join(target, to);
  mkdirSync(dirname(destination), { recursive: true });
  copyFileSync(join(repoSrc, from), destination);
}

console.log(`Synced ${files.length} Python engine files into public/pyengine/`);
