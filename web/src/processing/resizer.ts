/**
 * Resizes a source image to the working canvas size. Mirrors
 * processing/resizer.py's four methods, approximated with the Canvas
 * API's own resampling: the browser doesn't expose Pillow's exact
 * nearest/bilinear/bicubic/Lanczos kernels, so "Nearest" disables
 * smoothing (a true, pixel-identical match) and the other three map to
 * increasing `imageSmoothingQuality` levels, which is the closest
 * approximation Canvas offers without hand-writing resampling kernels.
 */

import type { RgbaBuffer } from "./quantizer";

export const ResizeMethod = {
  NEAREST: "Nearest",
  BILINEAR: "Bilinear",
  BICUBIC: "Bicubic",
  LANCZOS: "Lanczos",
} as const;

export type ResizeMethodValue = (typeof ResizeMethod)[keyof typeof ResizeMethod];

export const ALL_RESIZE_METHODS: ResizeMethodValue[] = [
  ResizeMethod.NEAREST,
  ResizeMethod.BILINEAR,
  ResizeMethod.BICUBIC,
  ResizeMethod.LANCZOS,
];

export function resizeImage(
  source: CanvasImageSource,
  sourceWidth: number,
  sourceHeight: number,
  width: number,
  height: number,
  method: ResizeMethodValue,
): RgbaBuffer {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;

  const ctx = canvas.getContext("2d")!;

  if (method === ResizeMethod.NEAREST) {
    ctx.imageSmoothingEnabled = false;
  } else {
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = method === ResizeMethod.BILINEAR ? "low" : method === ResizeMethod.BICUBIC ? "medium" : "high";
  }

  ctx.drawImage(source, 0, 0, sourceWidth, sourceHeight, 0, 0, width, height);

  const { data } = ctx.getImageData(0, 0, width, height);

  return { data, width, height };
}
