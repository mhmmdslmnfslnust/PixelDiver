/**
 * Wraps every setting field already in index.html's #controls-panel:
 * keeps them internally consistent (aspect-ratio cascading,
 * enable/disable rules, the cell-size label) and reports outward with
 * a single onChange callback plus getValues()/setValues(), instead of
 * the main app enumerating a dozen fields by hand. Mirrors
 * ui/controls_panel.py.
 */

import { ALL_DITHER_METHODS, type DitherMethodValue } from "../processing/ditherMethod";
import { ALL_REDUCTION_METHODS, ReductionMethod, type ReductionMethodValue } from "../processing/reductionMethod";
import { ALL_RESIZE_METHODS, type ResizeMethodValue } from "../processing/resizer";

const MAX_CANVAS_SIZE = 512;
const COLOUR_OPTIONS = [1, 2, 4, 8, 16, 32, 64, 128, 256];

export interface ControlValues {
  width: number;
  height: number;
  lockAspectRatio: boolean;
  resizeMethod: ResizeMethodValue;
  paletteReduction: boolean;
  reductionMethod: ReductionMethodValue;
  paletteName: string;
  colourCount: number;
  perceptualMatching: boolean;
  ditherMethod: DitherMethodValue;
  showGrid: boolean;
  cellSize: number;
}

function el<T extends HTMLElement>(id: string): T {
  const found = document.getElementById(id);
  if (!found) throw new Error(`Missing #${id}`);
  return found as T;
}

export class ControlsPanel {
  aspectRatio = 1;

  private readonly widthSlider = el<HTMLInputElement>("width-slider");
  private readonly widthInput = el<HTMLInputElement>("width-input");
  private readonly heightSlider = el<HTMLInputElement>("height-slider");
  private readonly heightInput = el<HTMLInputElement>("height-input");
  private readonly lockRatio = el<HTMLInputElement>("lock-ratio");
  private readonly resizeMethodSelect = el<HTMLSelectElement>("resize-method");
  private readonly reductionMethodSelect = el<HTMLSelectElement>("reduction-method");
  private readonly colourCountSelect = el<HTMLSelectElement>("colour-count");
  private readonly paletteCheckbox = el<HTMLInputElement>("palette-checkbox");
  private readonly paletteDropdown = el<HTMLSelectElement>("palette-dropdown");
  private readonly perceptualCheckbox = el<HTMLInputElement>("perceptual-checkbox");
  private readonly ditherMethodSelect = el<HTMLSelectElement>("dither-method");
  private readonly gridCheckbox = el<HTMLInputElement>("grid-checkbox");
  private readonly cellSizeSlider = el<HTMLInputElement>("cell-size-slider");
  private readonly cellSizeLabel = el<HTMLElement>("cell-size-label");

  private changeCallback: (() => void) | null = null;

  constructor() {
    this.populateSelect(this.resizeMethodSelect, ALL_RESIZE_METHODS);
    this.populateSelect(this.reductionMethodSelect, ALL_REDUCTION_METHODS);
    this.populateSelect(
      this.colourCountSelect,
      COLOUR_OPTIONS.map(String),
    );
    this.colourCountSelect.value = "32";
    this.populateSelect(this.ditherMethodSelect, ALL_DITHER_METHODS);

    this.connectSignals();
    this.syncEnabledState();
  }

  onChange(callback: () => void): void {
    this.changeCallback = callback;
  }

  private emitChanged(): void {
    this.changeCallback?.();
  }

  private populateSelect(select: HTMLSelectElement, values: string[]): void {
    select.replaceChildren(...values.map((v) => new Option(v, v)));
  }

  private connectSignals(): void {
    this.widthSlider.addEventListener("input", () => this.onWidthChanged(Number(this.widthSlider.value)));
    this.widthInput.addEventListener("change", () => this.onWidthChanged(Number(this.widthInput.value)));

    this.heightSlider.addEventListener("input", () => this.onHeightChanged(Number(this.heightSlider.value)));
    this.heightInput.addEventListener("change", () => this.onHeightChanged(Number(this.heightInput.value)));

    this.resizeMethodSelect.addEventListener("change", () => this.emitChanged());

    this.reductionMethodSelect.addEventListener("change", () => this.onReductionMethodChanged());
    this.paletteCheckbox.addEventListener("change", () => this.onReductionMethodChanged());

    this.colourCountSelect.addEventListener("change", () => this.emitChanged());
    this.paletteDropdown.addEventListener("change", () => this.emitChanged());
    this.perceptualCheckbox.addEventListener("change", () => this.emitChanged());
    this.ditherMethodSelect.addEventListener("change", () => this.emitChanged());
    this.gridCheckbox.addEventListener("change", () => this.emitChanged());

    this.cellSizeSlider.addEventListener("input", () => this.onCellSizeChanged(Number(this.cellSizeSlider.value)));
  }

  private onWidthChanged(value: number): void {
    this.widthSlider.value = String(value);
    this.widthInput.value = String(value);

    if (this.lockRatio.checked) {
      const height = Math.max(5, Math.min(MAX_CANVAS_SIZE, Math.round(value / this.aspectRatio)));
      this.heightSlider.value = String(height);
      this.heightInput.value = String(height);
    }

    this.emitChanged();
  }

  private onHeightChanged(value: number): void {
    this.heightSlider.value = String(value);
    this.heightInput.value = String(value);

    if (this.lockRatio.checked) {
      const width = Math.max(5, Math.min(MAX_CANVAS_SIZE, Math.round(value * this.aspectRatio)));
      this.widthSlider.value = String(width);
      this.widthInput.value = String(width);
    }

    this.emitChanged();
  }

  private onCellSizeChanged(value: number): void {
    this.cellSizeLabel.textContent = `${value} px`;
    this.emitChanged();
  }

  private onReductionMethodChanged(): void {
    this.syncEnabledState();
    this.emitChanged();
  }

  syncEnabledState(): void {
    const automatic = this.reductionMethodSelect.value !== ReductionMethod.CUSTOM_PALETTE;
    const enabled = this.paletteCheckbox.checked;

    this.reductionMethodSelect.disabled = !enabled;
    this.paletteDropdown.disabled = !enabled || automatic || this.paletteDropdown.options.length === 0;
    this.colourCountSelect.disabled = !(enabled && automatic);
    this.ditherMethodSelect.disabled = !enabled;
    this.perceptualCheckbox.disabled = !enabled;
  }

  setAvailablePalettes(names: string[]): void {
    const current = this.paletteDropdown.value;

    this.paletteDropdown.replaceChildren(...names.map((n) => new Option(n, n)));

    if (names.includes(current)) this.paletteDropdown.value = current;

    const hasPalettes = names.length > 0;
    if (!hasPalettes) this.paletteCheckbox.checked = false;
    this.paletteCheckbox.disabled = !hasPalettes;

    this.syncEnabledState();
  }

  setDimensions(width: number, height: number): void {
    this.widthSlider.value = String(width);
    this.widthInput.value = String(width);
    this.heightSlider.value = String(height);
    this.heightInput.value = String(height);
  }

  fitToCanvas(width: number, height: number, maxSize = MAX_CANVAS_SIZE): [number, number] {
    const scale = Math.min(1, maxSize / width, maxSize / height);
    return [Math.max(5, Math.round(width * scale)), Math.max(5, Math.round(height * scale))];
  }

  getValues(): ControlValues {
    return {
      width: Number(this.widthSlider.value),
      height: Number(this.heightSlider.value),
      lockAspectRatio: this.lockRatio.checked,
      resizeMethod: this.resizeMethodSelect.value as ResizeMethodValue,
      paletteReduction: this.paletteCheckbox.checked,
      reductionMethod: this.reductionMethodSelect.value as ReductionMethodValue,
      paletteName: this.paletteDropdown.value,
      colourCount: Number(this.colourCountSelect.value),
      perceptualMatching: this.perceptualCheckbox.checked,
      ditherMethod: this.ditherMethodSelect.value as DitherMethodValue,
      showGrid: this.gridCheckbox.checked,
      cellSize: Number(this.cellSizeSlider.value),
    };
  }

  setValues(values: Partial<ControlValues>): void {
    if (values.width !== undefined && values.height !== undefined) {
      this.setDimensions(values.width, values.height);
    }
    if (values.lockAspectRatio !== undefined) this.lockRatio.checked = values.lockAspectRatio;
    if (values.resizeMethod !== undefined) this.resizeMethodSelect.value = values.resizeMethod;
    if (values.paletteReduction !== undefined) this.paletteCheckbox.checked = values.paletteReduction;
    if (values.reductionMethod !== undefined) this.reductionMethodSelect.value = values.reductionMethod;
    if (values.paletteName) this.paletteDropdown.value = values.paletteName;
    if (values.colourCount !== undefined) this.colourCountSelect.value = String(values.colourCount);
    if (values.perceptualMatching !== undefined) this.perceptualCheckbox.checked = values.perceptualMatching;
    if (values.ditherMethod !== undefined) this.ditherMethodSelect.value = values.ditherMethod;
    if (values.showGrid !== undefined) this.gridCheckbox.checked = values.showGrid;
    if (values.cellSize !== undefined) {
      this.cellSizeSlider.value = String(values.cellSize);
      this.cellSizeLabel.textContent = `${values.cellSize} px`;
    }

    this.syncEnabledState();
    this.emitChanged();
  }
}
