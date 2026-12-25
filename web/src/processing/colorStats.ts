/**
 * Counts how many pixels use each color in a processed image, for the
 * color legend. Mirrors processing/color_stats.py.
 */

import type { RGB } from "./colorConvert";
import type { Palette } from "./palette";
import type { RgbaBuffer } from "./quantizer";

export interface ColorUsage {
  rgb: RGB;
  count: number;
  name: string | null;
  code: string | null;
}

export function computeUsage(buffer: RgbaBuffer, palette: Palette | null): { usage: ColorUsage[]; total: number } {
  const counts = new Map<number, number>();

  for (let i = 0; i < buffer.data.length; i += 4) {
    const key = (buffer.data[i] << 16) | (buffer.data[i + 1] << 8) | buffer.data[i + 2];
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }

  const lookup = new Map<number, { name: string; code: string }>();
  if (palette) {
    for (const colour of palette.colors) {
      const key = (colour.rgb[0] << 16) | (colour.rgb[1] << 8) | colour.rgb[2];
      lookup.set(key, { name: colour.name, code: colour.code });
    }
  }

  const usage: ColorUsage[] = [];
  let total = 0;

  for (const [key, count] of counts) {
    const entry = lookup.get(key);
    usage.push({
      rgb: [(key >> 16) & 0xff, (key >> 8) & 0xff, key & 0xff],
      count,
      name: entry?.name ?? null,
      code: entry?.code ?? null,
    });
    total += count;
  }

  usage.sort((a, b) => b.count - a.count);

  return { usage, total };
}
