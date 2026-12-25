/**
 * Suggest Settings wizard dialog. Mirrors ui/suggest_settings_dialog.py:
 * pick a goal and detail level, preview the explanation, then apply.
 */

import { ALL_DETAIL_LEVELS, ALL_GOALS, DetailLevel, Goal, suggestSettings, type SuggestedSettings } from "../processing/settingsAdvisor";

export class SuggestSettingsDialog {
  private readonly dialog = document.getElementById("suggest-dialog") as HTMLDialogElement;
  private readonly goalSelect = document.getElementById("suggest-goal") as HTMLSelectElement;
  private readonly detailSelect = document.getElementById("suggest-detail") as HTMLSelectElement;
  private readonly computeButton = document.getElementById("suggest-compute")!;
  private readonly applyButton = document.getElementById("suggest-apply") as HTMLButtonElement;
  private readonly explanation = document.getElementById("suggest-explanation")!;

  private result: SuggestedSettings | null = null;
  private onApplyCallback: ((settings: SuggestedSettings) => void) | null = null;

  private readonly source: CanvasImageSource;
  private readonly sourceWidth: number;
  private readonly sourceHeight: number;
  private readonly availablePalettes: string[];

  constructor(source: CanvasImageSource, sourceWidth: number, sourceHeight: number, availablePalettes: string[]) {
    this.source = source;
    this.sourceWidth = sourceWidth;
    this.sourceHeight = sourceHeight;
    this.availablePalettes = availablePalettes;

    this.goalSelect.replaceChildren(...ALL_GOALS.map((g) => new Option(g, g)));
    this.detailSelect.replaceChildren(...ALL_DETAIL_LEVELS.map((d) => new Option(d, d)));
    this.detailSelect.value = DetailLevel.MEDIUM;

    this.result = null;
    this.applyButton.disabled = true;
    this.explanation.textContent = 'Click "Suggest Settings" above to see a recommendation here.';

    this.computeButton.onclick = () => this.compute();
    this.applyButton.onclick = () => this.apply();
  }

  show(onApply: (settings: SuggestedSettings) => void): void {
    this.onApplyCallback = onApply;
    this.dialog.showModal();
  }

  private compute(): void {
    this.result = suggestSettings(
      this.source,
      this.sourceWidth,
      this.sourceHeight,
      this.goalSelect.value as (typeof Goal)[keyof typeof Goal],
      this.detailSelect.value as (typeof DetailLevel)[keyof typeof DetailLevel],
      this.availablePalettes,
    );

    this.explanation.replaceChildren(
      ...this.result.explanation.map((line) => {
        const p = document.createElement("div");
        p.textContent = `- ${line}`;
        return p;
      }),
    );

    this.applyButton.disabled = false;
  }

  private apply(): void {
    if (!this.result) return;
    this.onApplyCallback?.(this.result);
    this.dialog.close();
  }
}
