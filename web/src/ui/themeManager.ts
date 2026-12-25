/**
 * Light/dark theme: a `data-theme` attribute on <html> that style.css
 * keys its color variables off of. Defaults to the OS preference,
 * remembers an explicit choice in localStorage.
 */

const STORAGE_KEY = "pixeldiver.theme";

export type Theme = "light" | "dark";

function systemPrefersDark(): boolean {
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

function apply(theme: Theme): void {
  document.documentElement.setAttribute("data-theme", theme);
}

export function initTheme(): Theme {
  const saved = localStorage.getItem(STORAGE_KEY) as Theme | null;
  const theme: Theme = saved === "light" || saved === "dark" ? saved : systemPrefersDark() ? "dark" : "light";
  apply(theme);
  return theme;
}

export function toggleTheme(): Theme {
  const current = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  const next: Theme = current === "dark" ? "light" : "dark";
  apply(next);
  localStorage.setItem(STORAGE_KEY, next);
  return next;
}
