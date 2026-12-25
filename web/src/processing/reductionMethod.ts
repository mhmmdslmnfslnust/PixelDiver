export const ReductionMethod = {
  CUSTOM_PALETTE: "Custom Palette",
  MEDIAN_CUT: "Median Cut",
  OCTREE: "Octree",
} as const;

export type ReductionMethodValue = (typeof ReductionMethod)[keyof typeof ReductionMethod];

export const ALL_REDUCTION_METHODS: ReductionMethodValue[] = [
  ReductionMethod.CUSTOM_PALETTE,
  ReductionMethod.MEDIAN_CUT,
  ReductionMethod.OCTREE,
];
