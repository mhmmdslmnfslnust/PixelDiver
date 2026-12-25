/**
 * Automatic palette generation: Median Cut and Octree quantization,
 * run over the resized image to pick a target number of colors
 * automatically (as opposed to a user-supplied custom palette).
 * Mirrors processing/auto_palette.py, which delegates to Pillow's
 * built-in quantizer - here the two classic algorithms are implemented
 * directly, since no such library is available in the browser. Output
 * won't be byte-identical to Pillow's C implementation, but follows the
 * same well-known algorithms and gives comparable results.
 */

import type { RGB } from "./colorConvert";
import { ReductionMethod, type ReductionMethodValue } from "./reductionMethod";
import type { RgbaBuffer } from "./quantizer";
import type { PaletteColor } from "./palette";

function collectPixels(buffer: RgbaBuffer): { color: RGB; count: number }[] {
  const counts = new Map<number, number>();

  for (let i = 0; i < buffer.data.length; i += 4) {
    const key = (buffer.data[i] << 16) | (buffer.data[i + 1] << 8) | buffer.data[i + 2];
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }

  const result: { color: RGB; count: number }[] = [];
  for (const [key, count] of counts) {
    result.push({ color: [(key >> 16) & 0xff, (key >> 8) & 0xff, key & 0xff], count });
  }
  return result;
}

////////////////////////////////////////////////////////////////////////////
// Median Cut
////////////////////////////////////////////////////////////////////////////

interface Bucket {
  pixels: { color: RGB; count: number }[];
}

function channelRange(pixels: { color: RGB; count: number }[], channel: 0 | 1 | 2): number {
  let min = 255;
  let max = 0;
  for (const p of pixels) {
    const v = p.color[channel];
    if (v < min) min = v;
    if (v > max) max = v;
  }
  return max - min;
}

function widestChannel(pixels: { color: RGB; count: number }[]): 0 | 1 | 2 {
  const ranges: [0 | 1 | 2, number][] = [0, 1, 2].map((c) => [c as 0 | 1 | 2, channelRange(pixels, c as 0 | 1 | 2)]);
  ranges.sort((a, b) => b[1] - a[1]);
  return ranges[0][0];
}

function splitBucket(bucket: Bucket): Bucket[] {
  const channel = widestChannel(bucket.pixels);
  const sorted = [...bucket.pixels].sort((a, b) => a.color[channel] - b.color[channel]);

  const totalWeight = sorted.reduce((sum, p) => sum + p.count, 0);
  let running = 0;
  let splitAt = sorted.length - 1;

  for (let i = 0; i < sorted.length; i++) {
    running += sorted[i].count;
    if (running >= totalWeight / 2) {
      splitAt = i;
      break;
    }
  }

  const left = sorted.slice(0, splitAt + 1);
  const right = sorted.slice(splitAt + 1);

  if (right.length === 0) {
    // Degenerate split (every weight on one side) - fall back to an even
    // index split so the bucket still shrinks.
    const mid = Math.max(1, Math.floor(sorted.length / 2));
    return [{ pixels: sorted.slice(0, mid) }, { pixels: sorted.slice(mid) }];
  }

  return [{ pixels: left }, { pixels: right }];
}

function averageColor(pixels: { color: RGB; count: number }[]): RGB {
  let r = 0;
  let g = 0;
  let b = 0;
  let total = 0;

  for (const p of pixels) {
    r += p.color[0] * p.count;
    g += p.color[1] * p.count;
    b += p.color[2] * p.count;
    total += p.count;
  }

  return [Math.round(r / total), Math.round(g / total), Math.round(b / total)];
}

function medianCut(buffer: RgbaBuffer, colourCount: number): RGB[] {
  const pixels = collectPixels(buffer);

  if (pixels.length <= colourCount) {
    return pixels.map((p) => p.color);
  }

  let buckets: Bucket[] = [{ pixels }];

  while (buckets.length < colourCount) {
    // Split the bucket with the most pixels (by weight) that still has
    // more than one distinct color - the one splitting it will shrink
    // the most overall error.
    let candidateIndex = -1;
    let candidateWeight = -1;

    buckets.forEach((bucket, index) => {
      if (bucket.pixels.length <= 1) return;
      const weight = bucket.pixels.reduce((sum, p) => sum + p.count, 0);
      if (weight > candidateWeight) {
        candidateWeight = weight;
        candidateIndex = index;
      }
    });

    if (candidateIndex === -1) break;

    const [a, b] = splitBucket(buckets[candidateIndex]);
    buckets.splice(candidateIndex, 1, a, b);
  }

  return buckets.map((bucket) => averageColor(bucket.pixels));
}

////////////////////////////////////////////////////////////////////////////
// Octree (Gervautz-Purgathofer)
////////////////////////////////////////////////////////////////////////////

interface OctreeNode {
  isLeaf: boolean;
  pixelCount: number;
  r: number;
  g: number;
  b: number;
  children: (OctreeNode | null)[];
  level: number;
}

function createNode(level: number): OctreeNode {
  return { isLeaf: level === 7, pixelCount: 0, r: 0, g: 0, b: 0, children: new Array(8).fill(null), level };
}

function colorIndex(color: RGB, level: number): number {
  const shift = 7 - level;
  const bit = 1 << shift;
  return ((color[0] & bit ? 4 : 0) | (color[1] & bit ? 2 : 0) | (color[2] & bit ? 1 : 0)) as number;
}

function insertColor(node: OctreeNode, color: RGB, count: number, leaves: Set<OctreeNode>): void {
  if (node.isLeaf) {
    node.r += color[0] * count;
    node.g += color[1] * count;
    node.b += color[2] * count;
    node.pixelCount += count;
    leaves.add(node);
    return;
  }

  const index = colorIndex(color, node.level);
  if (!node.children[index]) {
    node.children[index] = createNode(node.level + 1);
  }
  insertColor(node.children[index]!, color, count, leaves);
}

function reduceOneLevel(root: OctreeNode, leaves: Set<OctreeNode>): void {
  // Finds the deepest node whose children are all leaves, and merges
  // them into it (turning it into a leaf itself) - repeatedly removing
  // the shallowest-impact node first keeps color error low.
  let best: OctreeNode | null = null;

  const visit = (node: OctreeNode): void => {
    if (node.isLeaf) return;
    const childNodes = node.children.filter((c): c is OctreeNode => c !== null);
    const allChildrenAreLeaves = childNodes.length > 0 && childNodes.every((c) => c.isLeaf);

    if (allChildrenAreLeaves && (best === null || node.level > best.level)) {
      best = node;
    }
    for (const child of childNodes) visit(child);
  };

  visit(root);

  if (!best) return;
  const node = best as OctreeNode;

  for (const child of node.children) {
    if (!child) continue;
    node.r += child.r;
    node.g += child.g;
    node.b += child.b;
    node.pixelCount += child.pixelCount;
    leaves.delete(child);
  }

  node.children = new Array(8).fill(null);
  node.isLeaf = true;
  leaves.add(node);
}

function octree(buffer: RgbaBuffer, colourCount: number): RGB[] {
  const pixels = collectPixels(buffer);

  if (pixels.length <= colourCount) {
    return pixels.map((p) => p.color);
  }

  const root = createNode(0);
  const leaves = new Set<OctreeNode>();

  for (const p of pixels) {
    insertColor(root, p.color, p.count, leaves);
  }

  // Safety cap: with pathological inputs this could in principle loop a
  // long time; pixel counts here are bounded by the working canvas
  // (<=512x512), so this is comfortably more than ever needed.
  let guard = 100000;
  while (leaves.size > colourCount && guard-- > 0) {
    reduceOneLevel(root, leaves);
  }

  return [...leaves].map((leaf) => [
    Math.round(leaf.r / leaf.pixelCount),
    Math.round(leaf.g / leaf.pixelCount),
    Math.round(leaf.b / leaf.pixelCount),
  ]);
}

////////////////////////////////////////////////////////////////////////////

export function generateAutoPalette(
  buffer: RgbaBuffer,
  colourCount: number,
  reductionMethod: ReductionMethodValue,
): PaletteColor[] {
  const colors =
    reductionMethod === ReductionMethod.OCTREE ? octree(buffer, colourCount) : medianCut(buffer, colourCount);

  return colors.map((rgb, i) => ({
    id: i + 1,
    name: `Colour ${i + 1}`,
    code: `A${i + 1}`,
    rgb,
  }));
}
