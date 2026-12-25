/**
 * Switches the four named panel arrangements (CSS grid classes on
 * #layout-root), persisted to localStorage. Mirrors ui/layout.py +
 * the layout half of ui/dock_layout.py - the desktop app's drag/float
 * docking itself has no browser equivalent, so these are fixed
 * presets rather than freely rearrangeable panels, which is the one
 * place this app's "full parity" is approximate rather than exact.
 */

export const Layout = {
  SIDE_BY_SIDE: "Side by Side",
  STACKED: "Stacked (Original over Result)",
  COMPARE_TABS: "Compare (Tabbed)",
  CONTROLS_ON_TOP: "Controls on Top",
} as const;

export type LayoutValue = (typeof Layout)[keyof typeof Layout];

export const ALL_LAYOUTS: LayoutValue[] = [
  Layout.SIDE_BY_SIDE,
  Layout.STACKED,
  Layout.COMPARE_TABS,
  Layout.CONTROLS_ON_TOP,
];

const CLASS_BY_LAYOUT: Record<LayoutValue, string> = {
  [Layout.SIDE_BY_SIDE]: "layout-side-by-side",
  [Layout.STACKED]: "layout-stacked",
  [Layout.COMPARE_TABS]: "layout-compare-tabs",
  [Layout.CONTROLS_ON_TOP]: "layout-controls-on-top",
};

const STORAGE_KEY = "pixeldiver.layout";

export class LayoutManager {
  private readonly root: HTMLElement;
  private readonly controlsPanel: HTMLElement;

  current: LayoutValue = Layout.SIDE_BY_SIDE;

  constructor(root: HTMLElement, controlsPanel: HTMLElement) {
    this.root = root;
    this.controlsPanel = controlsPanel;
  }

  apply(layout: LayoutValue): void {
    this.current = layout;

    for (const cls of Object.values(CLASS_BY_LAYOUT)) {
      this.root.classList.remove(cls);
    }
    this.root.classList.add(CLASS_BY_LAYOUT[layout]);
    this.root.classList.remove("active-processed");

    this.controlsPanel.classList.toggle("horizontal", layout === Layout.CONTROLS_ON_TOP);

    localStorage.setItem(STORAGE_KEY, layout);
  }

  restore(): LayoutValue {
    const saved = localStorage.getItem(STORAGE_KEY) as LayoutValue | null;
    const layout = saved && ALL_LAYOUTS.includes(saved) ? saved : Layout.SIDE_BY_SIDE;
    this.apply(layout);
    return layout;
  }

  /** Only meaningful in Compare (Tabbed): switches which of the two
   * image panels is visible. */
  showTab(panel: "original" | "processed"): void {
    this.root.classList.toggle("active-processed", panel === "processed");
  }
}
