/**
 * Suggest Settings: a small set of hand-written rules informed by
 * cheap image analysis, not a trained model - there's no labelled
 * dataset of "correct" settings to learn from, and no attempt to
 * pretend otherwise. Mirrors processing/settings_advisor.py exactly
 * (goal/detail tables, per-goal rules, explanations).
 */

import { DitherMethod, type DitherMethodValue } from "./ditherMethod";
import { ReductionMethod, type ReductionMethodValue } from "./reductionMethod";
import type { ResizeMethodValue } from "./resizer";

export const Goal = {
  PHYSICAL_CRAFT: "Physical craft (pencils, cross-stitch, beads...)",
  RETRO_GAME: "Retro game look",
  FLAT_ILLUSTRATION: "Flat illustration / logo",
  GENERAL_PIXEL_ART: "General pixel art",
} as const;

export type GoalValue = (typeof Goal)[keyof typeof Goal];

export const ALL_GOALS: GoalValue[] = [
  Goal.PHYSICAL_CRAFT,
  Goal.RETRO_GAME,
  Goal.FLAT_ILLUSTRATION,
  Goal.GENERAL_PIXEL_ART,
];

export const DetailLevel = { LOW: "Low", MEDIUM: "Medium", HIGH: "High" } as const;
export type DetailLevelValue = (typeof DetailLevel)[keyof typeof DetailLevel];
export const ALL_DETAIL_LEVELS: DetailLevelValue[] = [DetailLevel.LOW, DetailLevel.MEDIUM, DetailLevel.HIGH];

const COLOUR_OPTIONS = [1, 2, 4, 8, 16, 32, 64, 128, 256];

const SIZE_BY_GOAL_AND_DETAIL: Record<GoalValue, Record<DetailLevelValue, number>> = {
  [Goal.PHYSICAL_CRAFT]: { [DetailLevel.LOW]: 16, [DetailLevel.MEDIUM]: 32, [DetailLevel.HIGH]: 64 },
  [Goal.RETRO_GAME]: { [DetailLevel.LOW]: 16, [DetailLevel.MEDIUM]: 32, [DetailLevel.HIGH]: 48 },
  [Goal.FLAT_ILLUSTRATION]: { [DetailLevel.LOW]: 24, [DetailLevel.MEDIUM]: 48, [DetailLevel.HIGH]: 96 },
  [Goal.GENERAL_PIXEL_ART]: { [DetailLevel.LOW]: 32, [DetailLevel.MEDIUM]: 64, [DetailLevel.HIGH]: 128 },
};

const COLOUR_TARGET_BY_DETAIL: Record<DetailLevelValue, number> = {
  [DetailLevel.LOW]: 8,
  [DetailLevel.MEDIUM]: 16,
  [DetailLevel.HIGH]: 32,
};

function nearestColourOption(target: number): number {
  return COLOUR_OPTIONS.reduce((best, option) => (Math.abs(option - target) < Math.abs(best - target) ? option : best));
}

interface ImageStats {
  uniqueColors: number;
  edgeDensity: number;
}

function analyzeImage(source: CanvasImageSource, width: number, height: number, sampleSize = 150): ImageStats {
  const scale = Math.min(1, sampleSize / Math.max(width, height));
  const sampleWidth = Math.max(1, Math.round(width * scale));
  const sampleHeight = Math.max(1, Math.round(height * scale));

  const canvas = document.createElement("canvas");
  canvas.width = sampleWidth;
  canvas.height = sampleHeight;
  const ctx = canvas.getContext("2d")!;
  ctx.drawImage(source, 0, 0, width, height, 0, 0, sampleWidth, sampleHeight);

  const { data } = ctx.getImageData(0, 0, sampleWidth, sampleHeight);

  const seen = new Set<number>();
  const gray = new Float64Array(sampleWidth * sampleHeight);

  for (let i = 0, p = 0; i < data.length; i += 4, p++) {
    const key = (data[i] << 16) | (data[i + 1] << 8) | data[i + 2];
    seen.add(key);
    // Matches PIL's convert("L") luma weights.
    gray[p] = data[i] * 0.299 + data[i + 1] * 0.587 + data[i + 2] * 0.114;
  }

  let edgeCount = 0;

  for (let y = 0; y < sampleHeight; y++) {
    for (let x = 0; x < sampleWidth; x++) {
      const idx = y * sampleWidth + x;

      const left = x > 0 ? gray[idx - 1] : gray[idx];
      const right = x < sampleWidth - 1 ? gray[idx + 1] : gray[idx];
      const gx = x > 0 && x < sampleWidth - 1 ? (right - left) / 2 : right - left;

      const up = y > 0 ? gray[idx - sampleWidth] : gray[idx];
      const down = y < sampleHeight - 1 ? gray[idx + sampleWidth] : gray[idx];
      const gy = y > 0 && y < sampleHeight - 1 ? (down - up) / 2 : down - up;

      if (Math.hypot(gx, gy) > 25) edgeCount++;
    }
  }

  return {
    uniqueColors: seen.size,
    edgeDensity: edgeCount / (sampleWidth * sampleHeight),
  };
}

export interface SuggestedSettings {
  width: number;
  height: number;
  resizeMethod: ResizeMethodValue;
  paletteReduction: boolean;
  reductionMethod: ReductionMethodValue;
  paletteName: string;
  colourCount: number;
  perceptualMatching: boolean;
  ditherMethod: DitherMethodValue;
  showGrid: boolean;
  explanation: string[];
}

export function suggestSettings(
  source: CanvasImageSource,
  sourceWidth: number,
  sourceHeight: number,
  goal: GoalValue,
  detailLevel: DetailLevelValue,
  availablePalettes: string[],
  maxSize = 512,
): SuggestedSettings {
  const stats = analyzeImage(source, sourceWidth, sourceHeight);
  const explanation: string[] = [];

  const longSide = SIZE_BY_GOAL_AND_DETAIL[goal][detailLevel];
  const scale = longSide / Math.max(sourceWidth, sourceHeight);
  const outWidth = Math.max(5, Math.min(maxSize, Math.round(sourceWidth * scale)));
  const outHeight = Math.max(5, Math.min(maxSize, Math.round(sourceHeight * scale)));

  explanation.push(`Size set to about ${outWidth}x${outHeight}px for a '${detailLevel.toLowerCase()}' detail level.`);

  let colourCount = nearestColourOption(Math.min(COLOUR_TARGET_BY_DETAIL[detailLevel], stats.uniqueColors));

  let perceptualMatching = true;
  const paletteReduction = true;
  let paletteName = "";
  let ditherMethod: DitherMethodValue = DitherMethod.NONE;
  let showGrid = false;
  let resizeMethod: ResizeMethodValue = "Lanczos";
  let reductionMethod: ReductionMethodValue = ReductionMethod.OCTREE;

  if (goal === Goal.PHYSICAL_CRAFT) {
    showGrid = true;
    ditherMethod = DitherMethod.NONE;
    explanation.push(
      "Dithering left off and the grid turned on - both make the result easier to recreate by hand, one cell at a time.",
    );

    const namedPalette = availablePalettes.find((n) => n.toLowerCase().includes("basic"));
    if (namedPalette) {
      reductionMethod = ReductionMethod.CUSTOM_PALETTE;
      paletteName = namedPalette;
      explanation.push(
        `Using the '${namedPalette}' palette, since physical media usually means working from a fixed, named set of colors rather than an auto-generated one.`,
      );
    } else {
      reductionMethod = ReductionMethod.OCTREE;
      explanation.push(
        `No obviously-named palette was found, so colours are auto-picked (${colourCount}) instead - consider adding a CSV palette that matches your actual pencils/beads.`,
      );
    }
  } else if (goal === Goal.RETRO_GAME) {
    ditherMethod = DitherMethod.BAYER_4X4;
    resizeMethod = "Nearest";
    explanation.push(
      "Ordered (Bayer) dithering used instead of Floyd-Steinberg - it tiles into a regular pattern that reads as 'retro' rather than noisy.",
    );

    const retroPalette = availablePalettes.find((n) => ["gameboy", "pico8"].includes(n.toLowerCase()));
    if (retroPalette) {
      reductionMethod = ReductionMethod.CUSTOM_PALETTE;
      paletteName = retroPalette;
      explanation.push(`Using the '${retroPalette}' palette for an authentic limited colour set.`);
    } else {
      colourCount = Math.min(colourCount, 16);
      reductionMethod = ReductionMethod.OCTREE;
      explanation.push(`No built-in retro palette was found, so colours are auto-limited to ${colourCount}.`);
    }
  } else if (goal === Goal.FLAT_ILLUSTRATION) {
    ditherMethod = DitherMethod.NONE;
    reductionMethod = ReductionMethod.OCTREE;

    if (stats.uniqueColors <= 32) {
      colourCount = nearestColourOption(stats.uniqueColors);
      explanation.push(
        `This image already uses about ${stats.uniqueColors} colours, so the target was set close to that instead of reducing it further.`,
      );
    }

    explanation.push("Dithering left off, since flat illustration/logo art usually looks worse with texture added to it.");
  } else {
    reductionMethod = stats.edgeDensity > 0.12 ? ReductionMethod.OCTREE : ReductionMethod.MEDIAN_CUT;
    explanation.push(`${reductionMethod} automatic colour reduction picked based on how much fine detail this image has.`);

    if (colourCount <= 32) {
      ditherMethod = DitherMethod.FLOYD_STEINBERG;
      explanation.push("Floyd-Steinberg dithering turned on - at this few colours it noticeably smooths out banding in photos.");
    }
  }

  explanation.push("Perceptual (Oklab) colour matching turned on for a closer-looking match than plain RGB distance.");

  return {
    width: outWidth,
    height: outHeight,
    resizeMethod,
    paletteReduction,
    reductionMethod,
    paletteName,
    colourCount,
    perceptualMatching,
    ditherMethod,
    showGrid,
    explanation,
  };
}
