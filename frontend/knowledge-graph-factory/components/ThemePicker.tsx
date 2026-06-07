/**
 * ThemePicker — pill row of graph themes. Sits next to the RendererToggle
 * in .kg-top-actions so engine and theme are visibly orthogonal axes.
 *
 * Engine = which renderer (React Flow vs G6).
 * Theme  = which visual language (only meaningful on React Flow today).
 *
 * Selecting a theme writes localStorage and flips body[data-kg-theme].
 * No reload — the CSS cascade re-paints in place.
 */

import React from 'react';
import { THEMES, useTheme, type ThemeId } from './themes';

const ThemePicker: React.FC = () => {
  const [theme, setTheme] = useTheme();

  return (
    <div className="kg-theme-picker" role="group" aria-label="Graph theme">
      {THEMES.map((t) => (
        <button
          key={t.id}
          type="button"
          className={theme === t.id ? 'is-active' : ''}
          onClick={() => setTheme(t.id as ThemeId)}
          aria-pressed={theme === t.id}
          title={t.tagline}
        >
          {t.label}
        </button>
      ))}
    </div>
  );
};

export default ThemePicker;
