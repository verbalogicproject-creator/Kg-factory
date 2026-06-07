/**
 * ResizableHandle — vertical grab strip on the LEFT edge of the right
 * inspector panel. Drag to change the panel width on desktop; the value
 * persists in localStorage and is read back on mount.
 *
 * The actual width is held in a CSS custom property (--kg-panel-width)
 * that .kg-workspace's grid-template-columns consumes. We could plumb
 * the value through React props, but a CSS variable keeps the resize
 * cheap (no React re-render per pixel of drag) and lets future styles
 * (themes, overlays) read the same source.
 *
 * Mobile: this handle is hidden by CSS (display: none under 960px).
 * The mobile drawer is a different layout entirely.
 */

import React, { useEffect, useRef, useState } from 'react';

const STORAGE_KEY = 'kg-panel-width';
const CSS_VAR = '--kg-panel-width';
const DEFAULT_PX = 360;
const MIN_PX = 280;
const MAX_PX = 640;

function readWidth(): number {
  if (typeof window === 'undefined') return DEFAULT_PX;
  const raw = window.localStorage.getItem(STORAGE_KEY);
  const n = raw ? parseInt(raw, 10) : DEFAULT_PX;
  if (Number.isNaN(n)) return DEFAULT_PX;
  return Math.min(MAX_PX, Math.max(MIN_PX, n));
}

function applyWidth(px: number) {
  if (typeof document === 'undefined') return;
  document.documentElement.style.setProperty(CSS_VAR, `${px}px`);
}

const ResizableHandle: React.FC = () => {
  const [width, setWidth] = useState<number>(readWidth);
  const draggingRef = useRef(false);

  // Apply on mount + when width state changes.
  useEffect(() => {
    applyWidth(width);
  }, [width]);

  useEffect(() => {
    function onPointerMove(e: PointerEvent) {
      if (!draggingRef.current) return;
      // Width is the distance from the right edge of the viewport to the
      // pointer — dragging left makes the panel wider.
      const next = Math.min(
        MAX_PX,
        Math.max(MIN_PX, window.innerWidth - e.clientX),
      );
      applyWidth(next);
    }
    function onPointerUp() {
      if (!draggingRef.current) return;
      draggingRef.current = false;
      document.body.classList.remove('kg-resizing');
      // Sync the final width from the CSS var back to state so storage
      // gets the actual value (not the pre-drag state).
      const cssVal = getComputedStyle(document.documentElement)
        .getPropertyValue(CSS_VAR).trim();
      const px = parseInt(cssVal.replace('px', ''), 10);
      if (!Number.isNaN(px)) {
        setWidth(px);
        window.localStorage.setItem(STORAGE_KEY, String(px));
      }
    }
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    return () => {
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
    };
  }, []);

  function onPointerDown(e: React.PointerEvent) {
    draggingRef.current = true;
    document.body.classList.add('kg-resizing');
    // capture so the move/up listeners on window keep receiving events
    // even when the pointer leaves the handle's rect.
    (e.target as Element).setPointerCapture?.(e.pointerId);
  }

  return (
    <div
      className="kg-resize-handle"
      role="separator"
      aria-orientation="vertical"
      aria-label="Resize inspector panel"
      onPointerDown={onPointerDown}
    />
  );
};

export default ResizableHandle;
