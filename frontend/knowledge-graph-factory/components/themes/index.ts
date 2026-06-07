/**
 * Graph theme registry.
 *
 * CSS-only theming: we set `document.body.dataset.kgTheme = <name>` and
 * every theme's overrides live under `body[data-kg-theme="..."]` selectors
 * in index.css. This keeps the theme system small (no custom node/edge
 * React components needed for v1) while still producing dramatically
 * different visual languages.
 *
 * Future themes can graduate to custom node/edge components by exporting
 * `nodeTypes` / `edgeTypes` here and plumbing them through GraphView.
 */

import { useEffect, useState } from 'react';

export type ThemeId = 'default' | 'dossier';

export const THEMES: Array<{ id: ThemeId; label: string; tagline: string }> = [
  {
    id: 'default',
    label: 'Default',
    tagline: 'The shipping look',
  },
  {
    id: 'dossier',
    label: 'Dossier',
    tagline: 'Sharp corners, monospace IDs, investigation-board feel',
  },
];

const STORAGE_KEY = 'kg-theme';
const BODY_ATTR = 'data-kg-theme';
const DEFAULT_THEME: ThemeId = 'default';

function readTheme(): ThemeId {
  if (typeof window === 'undefined') return DEFAULT_THEME;
  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (raw === 'dossier' || raw === 'default') return raw;
  return DEFAULT_THEME;
}

function applyTheme(id: ThemeId) {
  if (typeof document === 'undefined') return;
  document.body.setAttribute(BODY_ATTR, id);
}

/**
 * useTheme — read + write the active theme. Calling setTheme persists
 * to localStorage and updates body[data-kg-theme]; the CSS cascade does
 * the rest. No reload needed because no React tree depends on the value
 * — the CSS variables under each [data-kg-theme] selector swap in place.
 */
export function useTheme(): [ThemeId, (next: ThemeId) => void] {
  const [theme, setThemeState] = useState<ThemeId>(readTheme);

  // Apply once on mount so the initial body attribute matches storage.
  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  // Sync if another tab changes the storage.
  useEffect(() => {
    const handler = () => setThemeState(readTheme());
    window.addEventListener('storage', handler);
    return () => window.removeEventListener('storage', handler);
  }, []);

  function setTheme(next: ThemeId) {
    if (next === theme) return;
    window.localStorage.setItem(STORAGE_KEY, next);
    setThemeState(next);
  }

  return [theme, setTheme];
}
