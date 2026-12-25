/**
 * Which space nearest-color distance is measured in. RGB is plain
 * Euclidean distance in sRGB - fast, fine for most images. Oklab
 * converts to a perceptually uniform space first, which tends to pick
 * visually closer colors for saturated/dark tones where raw RGB
 * distance diverges from how the difference actually looks.
 */
export const ColorSpace = {
  RGB: "RGB (fast)",
  OKLAB: "Oklab (perceptual)",
} as const;

export type ColorSpaceValue = (typeof ColorSpace)[keyof typeof ColorSpace];

export const ALL_COLOR_SPACES: ColorSpaceValue[] = [ColorSpace.RGB, ColorSpace.OKLAB];
