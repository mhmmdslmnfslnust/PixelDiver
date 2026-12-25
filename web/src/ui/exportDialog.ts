/**
 * Export dialog: pick a scale factor before saving the processed
 * image. Mirrors ui/export_dialog.py.
 */

const SCALES = [1, 2, 4, 8, 16, 32, 64];

export class ExportDialog {
  private readonly dialog = document.getElementById("export-dialog") as HTMLDialogElement;
  private readonly scaleSelect = document.getElementById("export-scale") as HTMLSelectElement;
  private readonly sizeLabel = document.getElementById("export-size-label")!;
  private readonly confirmButton = document.getElementById("export-confirm")!;

  private readonly imageWidth: number;
  private readonly imageHeight: number;

  constructor(imageWidth: number, imageHeight: number) {
    this.imageWidth = imageWidth;
    this.imageHeight = imageHeight;

    this.scaleSelect.replaceChildren(...SCALES.map((s) => new Option(`${s}\u00d7`, String(s))));
    this.scaleSelect.value = "16";
    this.scaleSelect.onchange = () => this.updateSizeLabel();
    this.updateSizeLabel();
  }

  private updateSizeLabel(): void {
    const scale = Number(this.scaleSelect.value);
    this.sizeLabel.textContent = `Final size: ${this.imageWidth * scale} x ${this.imageHeight * scale} px`;
  }

  show(onConfirm: (scale: number) => void): void {
    this.confirmButton.onclick = () => {
      onConfirm(Number(this.scaleSelect.value));
      this.dialog.close();
    };
    this.dialog.showModal();
  }
}
