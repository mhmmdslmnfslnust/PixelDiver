/**
 * Project save/load. Mirrors models/project.py's field set, with one
 * deliberate difference: the desktop format stores a path to the
 * source image on disk, because the file is assumed to still be there
 * later. A browser has no such stable path, so the image itself is
 * embedded as a data URL instead - a PixelDiver web project is a
 * single file that reproduces its result anywhere, not just on the
 * machine that made it.
 */

import type { DitherMethodValue } from "./ditherMethod";
import type { ReductionMethodValue } from "./reductionMethod";
import type { ResizeMethodValue } from "./resizer";

export const PROJECT_FORMAT = "pixeldiver-web-project";
export const PROJECT_VERSION = 1;

export interface ProjectState {
  imageDataUrl: string;
  imageName: string;
  width: number;
  height: number;
  lockAspectRatio: boolean;
  resizeMethod: ResizeMethodValue;
  paletteReduction: boolean;
  reductionMethod: ReductionMethodValue;
  paletteName: string;
  colourCount: number;
  perceptualMatching: boolean;
  ditherMethod: DitherMethodValue;
  showGrid: boolean;
  cellSize: number;
}

export function serializeProject(state: ProjectState): string {
  return JSON.stringify({ format: PROJECT_FORMAT, version: PROJECT_VERSION, ...state }, null, 2);
}

export function parseProject(text: string): ProjectState {
  const payload = JSON.parse(text);

  if (payload.format !== PROJECT_FORMAT) {
    throw new Error("Not a PixelDiver web project file.");
  }

  const required: (keyof ProjectState)[] = [
    "imageDataUrl",
    "imageName",
    "width",
    "height",
    "lockAspectRatio",
    "resizeMethod",
    "paletteReduction",
    "reductionMethod",
    "paletteName",
    "colourCount",
    "perceptualMatching",
    "ditherMethod",
    "showGrid",
    "cellSize",
  ];

  const missing = required.filter((field) => !(field in payload));
  if (missing.length > 0) {
    throw new Error(`Project file is missing field(s): ${missing.join(", ")}`);
  }

  const state: Record<string, unknown> = {};
  for (const field of required) state[field] = payload[field];
  return state as unknown as ProjectState;
}

export function downloadFile(filename: string, content: string, mimeType = "application/json"): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
