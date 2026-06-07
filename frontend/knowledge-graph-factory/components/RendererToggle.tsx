/**
 * RendererToggle — two-segment pill that swaps the graph visualizer
 * between React Flow (default) and G6 Topology.
 *
 * Why localStorage + reload:
 *   Layout.tsx mounts the renderer conditionally with isG6RendererEnabled()
 *   from G6GraphView.tsx. Without remounting the tree, the conditional
 *   would not re-evaluate. Reload is the cleanest remount path — and
 *   users expect a visualization switch to flicker.
 *
 *   Phase 3 introduces the Graph Themes layer; this toggle stays as the
 *   "engine" axis (React Flow vs G6 entirely) and the theme axis layers
 *   on top of the React Flow branch.
 */

import React, { useEffect, useState } from 'react';

type Renderer = 'react-flow' | 'g6';

const STORAGE_KEY = 'kg-renderer';

function readRenderer(): Renderer {
  if (typeof window === 'undefined') return 'react-flow';
  return window.localStorage.getItem(STORAGE_KEY) === 'g6'
    ? 'g6'
    : 'react-flow';
}

const RendererToggle: React.FC = () => {
  const [renderer, setRenderer] = useState<Renderer>(readRenderer);

  // Sync with the storage when another tab changes it. Cheap, defensive.
  useEffect(() => {
    const handler = () => setRenderer(readRenderer());
    window.addEventListener('storage', handler);
    return () => window.removeEventListener('storage', handler);
  }, []);

  function flip(next: Renderer) {
    if (next === renderer) return;
    if (next === 'g6') {
      window.localStorage.setItem(STORAGE_KEY, 'g6');
    } else {
      window.localStorage.removeItem(STORAGE_KEY);
    }
    window.location.reload();
  }

  return (
    <div className="kg-renderer-toggle" role="group" aria-label="Graph renderer">
      <button
        type="button"
        className={renderer === 'react-flow' ? 'is-active' : ''}
        onClick={() => flip('react-flow')}
        aria-pressed={renderer === 'react-flow'}
        title="React Flow renderer (default)"
      >
        React Flow
      </button>
      <button
        type="button"
        className={renderer === 'g6' ? 'is-active' : ''}
        onClick={() => flip('g6')}
        aria-pressed={renderer === 'g6'}
        title="G6 topology renderer"
      >
        G6 Topology
      </button>
    </div>
  );
};

export default RendererToggle;
