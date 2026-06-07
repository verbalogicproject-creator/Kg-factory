/**
 * AutoLayoutButton — fires a window event the active renderer listens to.
 * Each renderer applies its own algorithm:
 *   - React Flow → dagre (already in node_modules via @antv/g6)
 *   - G6 → G6's built-in 'force' / 'radial' / 'dagre' layouts
 *
 * Decoupling through an event means we don't need to know which renderer
 * is mounted from here — same pattern the cycle uses for kg-canvas-resize.
 *
 * Why a button at all: today's node positions come from the import
 * (whatever positions the source data happened to ship with). They're
 * not topology-aware. Tapping this rebalances them — biggest single
 * fix for "the visualizer's layout isn't right."
 */

import React from 'react';

export const AUTO_LAYOUT_EVENT = 'kg-auto-layout';

const AutoLayoutButton: React.FC = () => {
  function fire() {
    window.dispatchEvent(new CustomEvent(AUTO_LAYOUT_EVENT));
  }

  return (
    <button
      type="button"
      className="kg-auto-layout-button"
      onClick={fire}
      title="Re-layout the graph using topology-aware positions"
    >
      ⟳ Re-layout
    </button>
  );
};

export default AutoLayoutButton;
