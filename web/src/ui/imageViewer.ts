/**
 * Displays an image on a <canvas>, with mouse-wheel zoom and
 * click-drag pan. Mirrors ui/image_viewer.py's role (and its "pixelated"
 * crisp-scaling look), reimplemented with the scroll container's own
 * scrollLeft/scrollTop for panning rather than a custom transform -
 * simpler, and gets free scrollbars and momentum scrolling for free.
 */

export class ImageViewer {
  private readonly canvas: HTMLCanvasElement;
  private readonly container: HTMLElement;

  private zoom = 1;
  private dragging = false;
  private lastX = 0;
  private lastY = 0;

  constructor(canvas: HTMLCanvasElement, container: HTMLElement) {
    this.canvas = canvas;
    this.container = container;

    this.container.addEventListener("wheel", this.onWheel, { passive: false });
    this.canvas.addEventListener("mousedown", this.onMouseDown);
    window.addEventListener("mousemove", this.onMouseMove);
    window.addEventListener("mouseup", this.onMouseUp);
  }

  setSource(source: CanvasImageSource, width: number, height: number): void {
    this.canvas.width = width;
    this.canvas.height = height;

    const ctx = this.canvas.getContext("2d")!;
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, width, height);
    ctx.drawImage(source, 0, 0);

    this.zoom = 1;
    this.applyZoom();
  }

  clear(): void {
    const ctx = this.canvas.getContext("2d")!;
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    this.canvas.width = 0;
    this.canvas.height = 0;
  }

  private applyZoom(): void {
    this.canvas.style.width = `${this.canvas.width * this.zoom}px`;
    this.canvas.style.height = `${this.canvas.height * this.zoom}px`;
  }

  private onWheel = (event: WheelEvent): void => {
    if (this.canvas.width === 0) return;
    event.preventDefault();

    const factor = event.deltaY < 0 ? 1.1 : 1 / 1.1;
    this.zoom = Math.max(0.1, Math.min(32, this.zoom * factor));
    this.applyZoom();
  };

  private onMouseDown = (event: MouseEvent): void => {
    this.dragging = true;
    this.lastX = event.clientX;
    this.lastY = event.clientY;
  };

  private onMouseMove = (event: MouseEvent): void => {
    if (!this.dragging) return;

    this.container.scrollLeft -= event.clientX - this.lastX;
    this.container.scrollTop -= event.clientY - this.lastY;
    this.lastX = event.clientX;
    this.lastY = event.clientY;
  };

  private onMouseUp = (): void => {
    this.dragging = false;
  };
}
