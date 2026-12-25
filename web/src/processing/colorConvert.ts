/**
 * sRGB <-> Oklab conversion (Bjorn Ottosson's formulas, CC0).
 *
 * Oklab is a perceptually-uniform color space: Euclidean distance in
 * Oklab tracks how different two colors actually *look* far better than
 * Euclidean distance in raw sRGB does, especially for saturated and dark
 * colors. Kept in its own module so quantizer.ts can stay focused on
 * quantization/dithering rather than also being the place color-space
 * math lives - mirrors processing/color_convert.py on the desktop side.
 */

export type RGB = readonly [number, number, number];
export type Oklab = readonly [number, number, number];

function srgbToLinearScalar(c: number): number {
  const clamped = Math.max(0, Math.min(1, c));

  return clamped <= 0.04045 ? clamped / 12.92 : ((clamped + 0.055) / 1.055) ** 2.4;
}

function cbrtSigned(v: number): number {
  return v >= 0 ? Math.cbrt(v) : -Math.cbrt(-v);
}

/** Converts a single 0-255 RGB color to Oklab. */
export function rgbToOklab(rgb: RGB): Oklab {
  const r = srgbToLinearScalar(rgb[0] / 255);
  const g = srgbToLinearScalar(rgb[1] / 255);
  const b = srgbToLinearScalar(rgb[2] / 255);

  const l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b;
  const m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b;
  const s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b;

  const l_ = cbrtSigned(l);
  const m_ = cbrtSigned(m);
  const s_ = cbrtSigned(s);

  return [
    0.2104542553 * l_ + 0.793617785 * m_ - 0.0040720468 * s_,
    1.9779984951 * l_ - 2.428592205 * m_ + 0.4505937099 * s_,
    0.0259040371 * l_ + 0.7827717662 * m_ - 0.808675766 * s_,
  ];
}
