/**
 * Draws gridlines around each pixel, scaling the whole image up by
 * `cellSize` in the process - handy for tracing the result by hand.
 * Mirrors processing/grid_renderer.py.
 */

import type { RgbaBuffer } from "./quantizer";

export function renderGrid(buffer: RgbaBuffer, cellSize: number, gridColor = "rgb(180, 180, 180)"): HTMLCanvasElement {
  const source = document.createElement("canvas");
  source.width = buffer.width;
  source.height = buffer.height;
  source
    .getContext("2d")!
    .putImageData(new ImageData(new Uint8ClampedArray(buffer.data), buffer.width, buffer.height), 0, 0);

  const canvas = document.createElement("canvas");
  canvas.width = buffer.width * cellSize;
  canvas.height = buffer.height * cellSize;

  const ctx = canvas.getContext("2d")!;
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(source, 0, 0, canvas.width, canvas.height);

  ctx.strokeStyle = gridColor;
  ctx.lineWidth = 1;

  for (let x = 0; x <= buffer.width; x++) {
    const px = x * cellSize + 0.5;
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, canvas.height);
    ctx.stroke();
  }

  for (let y = 0; y <= buffer.height; y++) {
    const py = y * cellSize + 0.5;
    ctx.beginPath();
    ctx.moveTo(0, py);
    ctx.lineTo(canvas.width, py);
    ctx.stroke();
  }

  return canvas;
}
