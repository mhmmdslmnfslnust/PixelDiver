export const DitherMethod = {
  NONE: "None",
  FLOYD_STEINBERG: "Floyd-Steinberg",
  BAYER_2X2: "Ordered (Bayer 2x2)",
  BAYER_4X4: "Ordered (Bayer 4x4)",
  ATKINSON: "Atkinson",
} as const;

export type DitherMethodValue = (typeof DitherMethod)[keyof typeof DitherMethod];

export const ALL_DITHER_METHODS: DitherMethodValue[] = [
  DitherMethod.NONE,
  DitherMethod.FLOYD_STEINBERG,
  DitherMethod.BAYER_2X2,
  DitherMethod.BAYER_4X4,
  DitherMethod.ATKINSON,
];
