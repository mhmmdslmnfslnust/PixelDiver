/**
 * Central processing pipeline: resize -> palette reduction (+ optional
 * dithering) -> optional grid overlay. Mirrors processing/processor.py.
 */

import { generateAutoPalette } from "./autoPalette";
import { ReductionMethod, type ReductionMethodValue } from "./reductionMethod";
import { quantize, type RgbaBuffer } from "./quantizer";
import { DitherMethod, type DitherMethodValue } from "./ditherMethod";
import { ColorSpace, type ColorSpaceValue } from "./colorSpace";
import { renderGrid } from "./gridRenderer";
import { resizeImage, type ResizeMethodValue } from "./resizer";
import type { Palette, PaletteColor } from "./palette";

export interface ProcessOptions {
  width: number;
  height: number;
  resizeMethod: ResizeMethodValue;
  palette?: Palette | null;
  reductionMethod?: ReductionMethodValue;
  colourCount?: number;
  ditherMethod?: DitherMethodValue;
  colorSpace?: ColorSpaceValue;
  showGrid?: boolean;
  cellSize?: number;
  paletteReduction?: boolean;
}

export interface ProcessResult {
  /** The final buffer (post-grid, if a grid was requested). */
  buffer: RgbaBuffer;
  /** The buffer before any grid overlay - used for color-usage stats,
   * since the grid's own gray lines shouldn't be counted as "colors
   * used". */
  preGridBuffer: RgbaBuffer;
  paletteUsed: Palette | null;
}

function toRgbaBuffer(canvas: HTMLCanvasElement): RgbaBuffer {
  const ctx = canvas.getContext("2d")!;
  const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
  return { data, width: canvas.width, height: canvas.height };
}

export function processImage(source: CanvasImageSource, sourceWidth: number, sourceHeight: number, options: ProcessOptions): ProcessResult {
  const {
    width,
    height,
    resizeMethod,
    palette = null,
    reductionMethod = ReductionMethod.CUSTOM_PALETTE,
    colourCount = 32,
    ditherMethod = DitherMethod.NONE,
    colorSpace = ColorSpace.RGB,
    showGrid = false,
    cellSize = 20,
    paletteReduction = true,
  } = options;

  const buffer = resizeImage(source, sourceWidth, sourceHeight, width, height, resizeMethod);

  let paletteUsed: Palette | null = null;

  if (paletteReduction) {
    let colors: PaletteColor[] | null = null;

    if (reductionMethod === ReductionMethod.CUSTOM_PALETTE && palette) {
      colors = palette.colors;
    } else if (reductionMethod !== ReductionMethod.CUSTOM_PALETTE) {
      colors = generateAutoPalette(buffer, colourCount, reductionMethod);
    }

    if (colors && colors.length > 0) {
      quantize(
        buffer,
        colors.map((c) => c.rgb),
        ditherMethod,
        colorSpace,
      );
      paletteUsed = { name: palette?.name ?? `Automatic (${colourCount})`, colors };
    }
  }

  const preGridBuffer: RgbaBuffer = { data: new Uint8ClampedArray(buffer.data), width: buffer.width, height: buffer.height };

  let finalBuffer = buffer;

  if (showGrid) {
    const canvas = renderGrid(buffer, cellSize);
    finalBuffer = toRgbaBuffer(canvas);
  }

  return { buffer: finalBuffer, preGridBuffer, paletteUsed };
}
