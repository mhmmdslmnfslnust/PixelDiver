/**
 * Colour reduction: nearest-color matching plus every dither method
 * (none, ordered/Bayer, Floyd-Steinberg, Atkinson). Mirrors
 * processing/quantizer.py.
 *
 * The desktop version dispatches between a pure-Python and a numpy
 * nearest-color lookup depending on palette size, because numpy's
 * per-call overhead only pays off above ~24 colors. That split doesn't
 * exist here: there's no numpy, so a single scalar loop is used for
 * every palette size - canvas-sized images (max 512x512) run through it
 * in well under a second either way.
 */

import { rgbToOklab, type RGB } from "./colorConvert";
import { ColorSpace, type ColorSpaceValue } from "./colorSpace";
import { DitherMethod, type DitherMethodValue } from "./ditherMethod";

function clampByte(value: number): number {
  return Math.max(0, Math.min(255, Math.round(value)));
}

/** Precomputes, once per render, whatever the chosen color space needs
 * to compare a pixel against every palette color. */
function projectPalette(palette: RGB[], colorSpace: ColorSpaceValue): RGB[] {
  if (colorSpace === ColorSpace.OKLAB) {
    return palette.map(rgbToOklab);
  }
  return palette;
}

function projectColor(color: RGB, colorSpace: ColorSpaceValue): RGB {
  return colorSpace === ColorSpace.OKLAB ? rgbToOklab(color) : color;
}

function nearestIndex(point: RGB, projected: RGB[]): number {
  let bestIndex = 0;
  let bestDistance = Infinity;

  for (let i = 0; i < projected.length; i++) {
    const c = projected[i];
    const dx = point[0] - c[0];
    const dy = point[1] - c[1];
    const dz = point[2] - c[2];
    const distance = dx * dx + dy * dy + dz * dz;

    if (distance < bestDistance) {
      bestDistance = distance;
      bestIndex = i;
    }
  }

  return bestIndex;
}

const BAYER: Record<2 | 4, number[][]> = {
  2: [
    [0, 2],
    [3, 1],
  ],
  4: [
    [0, 8, 2, 10],
    [12, 4, 14, 6],
    [3, 11, 1, 9],
    [15, 7, 13, 5],
  ],
};

export interface RgbaBuffer {
  data: Uint8ClampedArray;
  width: number;
  height: number;
}

function pixelAt(buffer: RgbaBuffer, x: number, y: number): RGB {
  const i = (y * buffer.width + x) * 4;
  return [buffer.data[i], buffer.data[i + 1], buffer.data[i + 2]];
}

function setPixel(buffer: RgbaBuffer, x: number, y: number, rgb: RGB): void {
  const i = (y * buffer.width + x) * 4;
  buffer.data[i] = rgb[0];
  buffer.data[i + 1] = rgb[1];
  buffer.data[i + 2] = rgb[2];
}

/** Quantizes `buffer` in place to the given palette. */
export function quantize(
  buffer: RgbaBuffer,
  palette: RGB[],
  ditherMethod: DitherMethodValue,
  colorSpace: ColorSpaceValue,
): void {
  if (palette.length === 0) return;

  switch (ditherMethod) {
    case DitherMethod.FLOYD_STEINBERG:
      errorDiffusion(buffer, palette, colorSpace, [
        [1, 0, 7 / 16],
        [-1, 1, 3 / 16],
        [0, 1, 5 / 16],
        [1, 1, 1 / 16],
      ]);
      return;

    case DitherMethod.ATKINSON:
      errorDiffusion(buffer, palette, colorSpace, [
        [1, 0, 1 / 8],
        [2, 0, 1 / 8],
        [-1, 1, 1 / 8],
        [0, 1, 1 / 8],
        [1, 1, 1 / 8],
        [0, 2, 1 / 8],
      ]);
      return;

    case DitherMethod.BAYER_2X2:
      orderedDither(buffer, palette, colorSpace, 2);
      return;

    case DitherMethod.BAYER_4X4:
      orderedDither(buffer, palette, colorSpace, 4);
      return;

    default:
      nearestQuantization(buffer, palette, colorSpace);
  }
}

function nearestQuantization(buffer: RgbaBuffer, palette: RGB[], colorSpace: ColorSpaceValue): void {
  const projected = projectPalette(palette, colorSpace);

  for (let y = 0; y < buffer.height; y++) {
    for (let x = 0; x < buffer.width; x++) {
      const pixel = pixelAt(buffer, x, y);
      const point = projectColor(pixel, colorSpace);
      setPixel(buffer, x, y, palette[nearestIndex(point, projected)]);
    }
  }
}

/** A fixed per-pixel threshold pattern is added before matching,
 * instead of diffusing error between pixels - tiles predictably rather
 * than scattering noise. */
function orderedDither(
  buffer: RgbaBuffer,
  palette: RGB[],
  colorSpace: ColorSpaceValue,
  size: 2 | 4,
  spread = 40,
): void {
  const projected = projectPalette(palette, colorSpace);
  const base = BAYER[size];
  const n = size * size;

  for (let y = 0; y < buffer.height; y++) {
    for (let x = 0; x < buffer.width; x++) {
      const threshold = (base[y % size][x % size] + 0.5) / n - 0.5;
      const offset = threshold * spread;

      const pixel = pixelAt(buffer, x, y);
      const perturbed: RGB = [
        Math.max(0, Math.min(255, pixel[0] + offset)),
        Math.max(0, Math.min(255, pixel[1] + offset)),
        Math.max(0, Math.min(255, pixel[2] + offset)),
      ];

      const point = projectColor(perturbed, colorSpace);
      setPixel(buffer, x, y, palette[nearestIndex(point, projected)]);
    }
  }
}

/** Error-diffusion dithering (Floyd-Steinberg / Atkinson): each output
 * pixel's error is spread to the neighbor offsets/weights given in
 * `pattern`, inherently sequential since later pixels depend on earlier
 * corrections. */
function errorDiffusion(
  buffer: RgbaBuffer,
  palette: RGB[],
  colorSpace: ColorSpaceValue,
  pattern: ReadonlyArray<readonly [number, number, number]>,
): void {
  const projected = projectPalette(palette, colorSpace);

  for (let y = 0; y < buffer.height; y++) {
    for (let x = 0; x < buffer.width; x++) {
      const old = pixelAt(buffer, x, y);
      const point = projectColor(old, colorSpace);
      const chosen = palette[nearestIndex(point, projected)];

      setPixel(buffer, x, y, chosen);

      const error: readonly [number, number, number] = [
        old[0] - chosen[0],
        old[1] - chosen[1],
        old[2] - chosen[2],
      ];

      for (const [dx, dy, factor] of pattern) {
        const nx = x + dx;
        const ny = y + dy;

        if (nx < 0 || ny < 0 || nx >= buffer.width || ny >= buffer.height) continue;

        const neighbor = pixelAt(buffer, nx, ny);
        setPixel(buffer, nx, ny, [
          clampByte(neighbor[0] + error[0] * factor),
          clampByte(neighbor[1] + error[1] * factor),
          clampByte(neighbor[2] + error[2] * factor),
        ]);
      }
    }
  }
}
