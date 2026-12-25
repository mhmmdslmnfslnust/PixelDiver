/**
 * Colour Legend dialog: lists every color actually used in the
 * processed image, with a swatch and pixel count for each. Mirrors
 * ui/legend_dialog.py.
 */

import type { ColorUsage } from "../processing/colorStats";
import { downloadFile } from "../processing/project";

function hex(rgb: readonly [number, number, number]): string {
  return `#${rgb.map((c) => c.toString(16).padStart(2, "0")).join("").toUpperCase()}`;
}

export class LegendDialog {
  private readonly dialog = document.getElementById("legend-dialog") as HTMLDialogElement;
  private readonly summary = document.getElementById("legend-summary")!;
  private readonly body = document.getElementById("legend-body")!;
  private readonly exportButton = document.getElementById("legend-export")!;

  private usage: ColorUsage[] = [];
  private total = 0;

  constructor() {
    this.exportButton.addEventListener("click", () => this.exportCsv());
  }

  show(usage: ColorUsage[], total: number): void {
    this.usage = usage;
    this.total = total;

    this.summary.textContent = `${usage.length} colour(s) used across ${total} pixels.`;

    this.body.replaceChildren(
      ...usage.map((entry) => {
        const row = document.createElement("div");
        row.className = "legend-row";

        const swatch = document.createElement("span");
        swatch.className = "legend-swatch";
        swatch.style.background = `rgb(${entry.rgb.join(",")})`;

        const name = document.createElement("span");
        name.className = "legend-name";
        let label = entry.name || hex(entry.rgb);
        if (entry.code) label += ` (${entry.code})`;
        name.textContent = label;

        const count = document.createElement("span");
        count.className = "legend-count";
        const percent = total ? (100 * entry.count) / total : 0;
        count.textContent = `${entry.count} px - ${percent.toFixed(1)}%`;

        row.append(swatch, name, count);
        return row;
      }),
    );

    this.dialog.showModal();
  }

  private exportCsv(): void {
    const lines = ["Name,Code,R,G,B,Pixels,Percent"];

    for (const entry of this.usage) {
      const percent = this.total ? (100 * entry.count) / this.total : 0;
      lines.push(
        [entry.name ?? "", entry.code ?? "", entry.rgb[0], entry.rgb[1], entry.rgb[2], entry.count, percent.toFixed(2)].join(","),
      );
    }

    downloadFile("legend.csv", lines.join("\n"), "text/csv");
  }
}
