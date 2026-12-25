/**
 * Palette loading: parses the same CSV format the desktop app reads
 * from its palettes/ folder (Name,Code,R,G,B columns), either from a
 * bundled file fetched at startup or from a file the user uploads.
 * Mirrors processing/palette.py + models/palette.py.
 */

import type { RGB } from "./colorConvert";

export interface PaletteColor {
  id: number;
  name: string;
  code: string;
  rgb: RGB;
}

export interface Palette {
  name: string;
  colors: PaletteColor[];
}

/** The palettes bundled with the app, fetched from public/palettes/. */
export const BUNDLED_PALETTE_FILES = [
  "basic.csv",
  "gameboy.csv",
  "grayscale.csv",
  "pencil_colous.csv",
  "pico8.csv",
  "wplace.csv",
  "wplace_free.csv",
];

function parseCsv(text: string, name: string): Palette {
  const lines = text.trim().split(/\r?\n/);
  const header = lines[0].split(",").map((h) => h.trim().toLowerCase());

  const nameIndex = header.indexOf("name");
  const codeIndex = header.indexOf("code");
  const rIndex = header.indexOf("r");
  const gIndex = header.indexOf("g");
  const bIndex = header.indexOf("b");

  const colors: PaletteColor[] = [];

  for (let i = 1; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;

    const cells = line.split(",");

    colors.push({
      id: colors.length + 1,
      name: cells[nameIndex]?.trim() ?? `Colour ${colors.length + 1}`,
      code: cells[codeIndex]?.trim() ?? "",
      rgb: [Number(cells[rIndex]), Number(cells[gIndex]), Number(cells[bIndex])],
    });
  }

  return { name, colors };
}

function titleFromFilename(filename: string): string {
  return filename.replace(/\.csv$/i, "");
}

export async function loadBundledPalettes(): Promise<Palette[]> {
  const palettes = await Promise.all(
    BUNDLED_PALETTE_FILES.map(async (filename) => {
      const response = await fetch(`${import.meta.env.BASE_URL}palettes/${filename}`);
      if (!response.ok) return null;
      const text = await response.text();
      return parseCsv(text, titleFromFilename(filename));
    }),
  );

  return palettes.filter((p): p is Palette => p !== null).sort((a, b) => a.name.localeCompare(b.name));
}

export async function loadPaletteFromFile(file: File): Promise<Palette> {
  const text = await file.text();
  return parseCsv(text, titleFromFilename(file.name));
}

export function rgbValues(palette: Palette): RGB[] {
  return palette.colors.map((c) => c.rgb);
}
