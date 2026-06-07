# Frontend Touch-Up — 3-Phase Plan with Dogfood Gates

## Context

Hours of backend stabilization with no visible UI change. Mobile-portrait
screenshots reveal layout breakage. This plan ships visible progress in
**3 phases** with a **mandatory dogfood check between each** — every phase
must look obviously better on the phone before the next one lands.

Scope: **CSS + JSX layout changes**. Zero backend changes. Each phase is
its own commit, independently revertible. The graph data, API contract,
and RAG pipeline stay untouched.

Three known issues, three additional touch-ups, and one bigger creative
axis (Graph Themes) — distributed across the phases by risk.

---

## Phase 1 — CSS-only mobile layout fixes

**Goal:** Stop the header eating 25% of vertical space, stop the drawer
tab hiding behind the Command button, stop the MiniMap covering nodes.
Pure CSS in `frontend/knowledge-graph-factory/index.css`. No JSX changes.

### Edits

**1.1 Drawer tab clears Command button.**
`.kg-panel-tab` at `index.css:1068` sits at `right: 12px`. `.kg-command-button`
at `index.css:1089` sits at `right: 14px, bottom: 78px`. Same vertical band.

Fix: re-anchor the tab to **center-bottom** of the drawer's collapsed
edge. `right: auto; left: 50%; transform: translateX(-50%)`. Reads as
"pull me up" by symmetry, no overlap with the Command button.

**1.2 MiniMap right-sized at mobile width.**
Add a media query: `max-width: 760px` → `.kg-minimap { display: none; }`.
On a phone the canvas already shows the whole graph in one pinch-zoom,
the MiniMap is just clutter.

Need to add `className="kg-minimap"` to React Flow's `<MiniMap />` in
`components/GraphView.tsx` for the rule to take.

**1.3 Header collapses cleanly.**
Today: kicker + title + status stacked vertically, then a wrapping row
of (Profile, agent-key, Controls, Pause directives, Gaps, Review N).

CSS-only collapse under 760px:
- Hide the "NLKE GRAPH INTELLIGENCE WORKSPACE" kicker (redundant with
  the page header below it)
- Stack the agent-key field as a single line below the title (not
  inline)
- Hide secondary status pills (Pause directives, Gaps, Review N) —
  exposed in Phase 2 via the overflow menu

Result: ~5 wrapping rows → 2 lines.

**1.4 De-duplicate the navigation.**
Today: left rail `[B G Q R M]` icons AND a bottom nav with the same
five routes. Pick one per breakpoint:
- ≤760px: bottom nav only
- ≥960px: left sidebar only
- 760-960: bottom nav (transitional)

Pure CSS with `display: none` in two media queries.

**1.5 MiniMap palette match.**
While we're touching `<MiniMap />`, pass
`maskColor="rgba(7, 16, 28, 0.85)"` + `nodeColor={n => n.data?.color ||
'#5d75a3'}` so it stops shouting bright primary colors against the dark
canvas.

### Files

- `frontend/knowledge-graph-factory/index.css` — 4 media query blocks
- `frontend/knowledge-graph-factory/components/GraphView.tsx` —
  `<MiniMap className="kg-minimap" style={{…}} … />`

### Commit message

```
fix(frontend): mobile layout — drawer tab, minimap, header, nav dedup
```

---

## 🍽 Dogfood Gate 1

Before Phase 2 starts, on the actual phone at `localhost:3000`:

- [ ] **Header is ≤2 rows** at mobile width. Not 5.
- [ ] **Drawer "Details" tab is visible** without scrolling, not behind
      the Command button.
- [ ] **MiniMap is hidden** (or shrunken + dark-themed) at portrait
      mobile. Canvas shows nodes where the MiniMap used to be.
- [ ] **Only one nav** is visible: bottom on phone, left rail on desktop.
- [ ] Nothing **else** broke — chat sheet opens, panel slides up, tabs
      switch, graph still renders, profile dropdown still works.
- [ ] Rotate to landscape: layout adapts, no overflow.

**If any check fails** → `git revert` the Phase 1 commit, diagnose,
re-land. Don't progress to Phase 2 carrying breakage.

**If all checks pass** → commit your `git reflog` somewhere, screenshot
the new state so you can compare against Phase 2.

---

## Phase 2 — G6 toggle + fit-to-view + label hygiene

**Goal:** The headline user-facing change — the G6 toggle becomes a real
UI control, and both renderers auto-fit when the canvas resizes. This is
the answer to "hours of work, no visible result."

### Edits

**2.1 Renderer toggle in WorkspaceToolbar.**

A two-segment pill, same shape as existing buttons, sitting in
`components/WorkspaceToolbar.tsx`:

```
┌──────────────────────────────────┐
│  React Flow  │  G6 Topology      │
└──────────────────────────────────┘
       ↑           ↑
      active     hover
```

State source: `localStorage.getItem('kg-renderer')`. State write:
`localStorage.setItem('kg-renderer', value); window.location.reload()`.
The reload-on-flip is intentional — `Layout.tsx:763` mounts the
renderer conditionally with `isG6RendererEnabled()`, so a re-render
won't pick up the change without remount. Reload is the cleanest
remount in this codebase.

Users expect a visualization switch to flicker. Don't fight it.

**Aesthetic note:** match the existing toolbar pill style — same
border radius, same background, same typography. New widgets that
break the existing language feel pasted-on.

**2.2 Fit-to-view on mount AND on `kg-canvas-resize`.**

The cycle already dispatches `window.dispatchEvent(new Event(
'kg-canvas-resize'))` from Layout when panels open/close (line 229ish).
Nothing currently listens. Wire both renderers to it.

React Flow side in `components/GraphView.tsx`:
```tsx
const [rfInstance, setRfInstance] = useState<ReactFlowInstance | null>(null);

useEffect(() => {
  if (!rfInstance) return;
  const handler = () => rfInstance.fitView({ padding: 0.15, duration: 200 });
  window.addEventListener('kg-canvas-resize', handler);
  return () => window.removeEventListener('kg-canvas-resize', handler);
}, [rfInstance]);

<ReactFlow onInit={setRfInstance} … />
```

G6 side in `components/G6GraphView.tsx`:
```tsx
useEffect(() => {
  const g = graphRef.current;
  if (!g) return;
  const handler = () => g.fitView();
  window.addEventListener('kg-canvas-resize', handler);
  return () => window.removeEventListener('kg-canvas-resize', handler);
}, []);
```

About 20 lines total. Single biggest win for the "layout isn't right"
complaint, because the canvas was *never* refitting when the inspector
opened.

**2.3 Node label truncation budget.**
CSS-only ellipsis on the React Flow custom node label + `title={n.name}`
prop so hover shows the full string. Replaces mid-word cuts like
"EXT ATION H FILES" with clean `Context Preservation Through Files…`.

If labels live in a separate `Node*.tsx` component, the change is one
prop + 3 CSS lines. If they're inline in `GraphView.tsx`, same.

**2.4 Header overflow menu (the "⋯" promised in Phase 1.3).**
Now that we're in JSX territory, surface the pills hidden in Phase 1.3
behind a single overflow button in the header. Tap "⋯" → small menu
with `Pause directives | Gaps | Review N`. Reuses existing
`ClaudeControlsPanel` patterns for the menu sheet.

**2.5 Status indicator surfaces real signal.**
"KG Studio ready" → live counts. Three dots + tooltip:
- 🟢 308 nodes / 520 edges / 308 vectors (sqlite_vec)
- 🟡 if any source is degraded
- 🔴 if backend health is failing

Source the data from existing `/api/health` and `/api/stats` endpoints
that the page already fetches. No new API calls. Just rendering data
the page has thrown away.

### Files

- `components/WorkspaceToolbar.tsx` — toggle pill + overflow menu (~50 lines)
- `components/GraphView.tsx` — fit-to-view wiring + label ellipsis (~20 lines)
- `components/G6GraphView.tsx` — fit-to-view wiring (~10 lines)
- `components/Layout.tsx` — surface health stats to toolbar via existing
  state (~5 lines)
- `index.css` — toggle pill styles, overflow menu, status dots

### Commit message

```
feat(frontend): G6 renderer toggle, canvas fit-to-view, live status
```

---

## 🍽 Dogfood Gate 2

On the phone:

- [ ] **Renderer toggle visible** in the toolbar. Tapping "G6 Topology"
      reloads and the canvas renders via G6.
- [ ] **Fit-to-view works:** open Inspector → canvas rebalances; close
      Inspector → canvas re-expands. Same in both renderers.
- [ ] **No labels chop mid-word** anywhere on the canvas. Long names
      truncate cleanly with `…`.
- [ ] **Header status counts are live** — "308 nodes / 520 edges / 308
      vectors" or whatever the current data is.
- [ ] **Overflow menu** works for the hidden status pills.
- [ ] No regression of Phase 1.

**If checks fail** → revert just Phase 2. Phase 1 stays in.

**If checks pass** → take a fresh screenshot. The "hours of work, no
visible change" critique is now resolved — there are real visible
changes the user can point at.

---

## Phase 3 — Graph Themes + resizable panel + auto-layout

**Goal:** Treat React Flow as a *family of themed renderers*, not a
single visualizer. Add a resizable panel for desktop. Add an auto-layout
button so first-paint isn't dependent on whatever positions the import
left behind. This is where the work goes from "fixed bugs" to "actually
better than before."

### 3.1 Graph Themes — the creative axis

**Premise:** React Flow's strength is full control over the node + edge
render functions. The cycle hasn't exploited this — there's one default
node type and that's the whole visual language. We can ship a *theme
system* that swaps in different visual languages for the same data.

**The toggle becomes:**

```
┌──────────────────────────────────────────────────────────┐
│  Theme:  ◉ Default  ○ Editorial  ○ Minimal  ○ Dossier    │
│  Engine: ◉ React Flow  ○ G6 Topology                     │
└──────────────────────────────────────────────────────────┘
```

Two orthogonal axes. Theme is a React Flow concept (G6 has its own
look). Engine is the renderer choice.

**Theme definitions:**

| Theme | Node | Edge | Background | Vibe |
|---|---|---|---|---|
| **Default** | current rectangles, type-tinted | thin grey, no animation | dot grid | what you have today |
| **Editorial** | larger cards, type label as a small pill on top, generous padding, drop shadow | thicker lines with arrowheads, label visible on hover | dot grid, lighter | magazine feature spread |
| **Minimal** | small circles, name floats next to them, no fill | thin lines, no arrowheads | empty | systems architecture sketch |
| **Dossier** | dark cards with sharp corners, monospace ID at top, name below in serif, type as left-edge color stripe | colored by edge type, animated dash | grid (lines) | investigation board, intelligence aesthetic |

Each theme lives in `components/themes/<name>/`:
```
themes/
  default/
    Node.tsx      // custom React Flow node
    Edge.tsx      // custom edge component (optional)
    palette.ts    // node-type → color map
    background.tsx // React Flow Background variant + tint
  editorial/
    ...
```

Layout consumes the active theme via a `useTheme()` hook backed by
localStorage. The renderer toggle becomes a theme picker; G6 is one
option in the picker that switches engines entirely.

**This is the answer to "we could use React Flow for more Graph themes."**
React Flow isn't a single look — it's a *render harness* for any look
you can express with React components. The cycle treated it as
"the default renderer"; Phase 3 treats it as a theming engine.

**Initial implementation:** Default + one new theme (recommend
**Dossier** — investigation-board aesthetic matches a knowledge graph
workbench's purpose). Adds ~200 lines (one theme module + the picker +
the hook). Subsequent themes are additive.

### 3.2 Resizable right panel (desktop only)

`index.css:674` fixes the right panel at 392px on desktop. A 1440px
viewport has room for 480-560px. Add a drag handle on the panel's left
edge, persist width to `localStorage('kg-panel-width')`.

~80 lines: one `ResizableHandle.tsx` component, one CSS rule, one
useEffect to read/write localStorage. Mobile drawer behavior is
unchanged (it's a different layout mode entirely).

### 3.3 Auto-layout button

The single biggest fix for "the visualizer's layout isn't right."
Today's positions come from whatever the import wrote — they're not
topology-aware. An auto-layout button runs a real graph layout
algorithm against the current node + edge set.

Algorithm choice:
- React Flow side: `dagre` (hierarchical, deterministic) or `elkjs`
  (more layout options, bigger dep)
- G6 side: G6's built-in `force`, `radial`, `dagre` layouts — already
  in the engine, just need a UI to pick one

Button location: WorkspaceToolbar, next to the theme/engine picker.
Click → re-layout the visible graph, animate to new positions over
~400ms. Positions persist via the existing `/api/positions` endpoint
once the user is happy with the result.

### Files

- `components/themes/default/` — extract current node + edge styles
  into a theme module (~80 lines)
- `components/themes/dossier/` — new theme (~100 lines)
- `components/themes/index.ts` — theme registry + `useTheme()` hook
  (~40 lines)
- `components/WorkspaceToolbar.tsx` — theme picker, auto-layout button
  (~40 lines additions)
- `components/GraphView.tsx` — consume theme via hook, plug node/edge
  components in (~20 lines)
- `components/ResizableHandle.tsx` — new (~80 lines)
- `index.css` — resize handle styles, theme picker styles
- `package.json` — add `dagrejs` (15KB gzipped)

### Commit message

```
feat(frontend): Graph Themes, resizable panel, auto-layout
```

---

## 🍽 Dogfood Gate 3

- [ ] **Theme picker shows 2+ themes.** Switching themes redraws the
      same data with a completely different look. The Dossier theme
      should feel like an entirely different app.
- [ ] **G6 engine still works** under the new picker UI (it's now one
      option in the picker, not a separate toggle).
- [ ] **Resizable panel** works on desktop. Drag handle visible.
      Resize persists across reload.
- [ ] **Auto-layout** button rebalances the graph from its current
      positions to topology-aware ones. Tap → graph reorganizes over
      ~400ms.
- [ ] No regression of Phase 1 or 2.

**If checks pass** → ship it. The "hours of work" critique is fully
answered: you have a theme system, a working renderer picker, a
resizable workspace, and topology-aware layout.

---

## What's deliberately NOT in this plan

- Anything touching `/api/*` endpoints
- Anything touching the SQLite or sqlite-vec data layers
- Anything touching the SAG agent flow or chat behavior
- New routes or page navigation
- Authentication or RBAC changes

The plan is layout + visual only. The hardest tests of "did this break
RAG?" don't apply because we didn't touch anything RAG.

## Files index (cumulative)

| File | Phase 1 | Phase 2 | Phase 3 |
|---|---|---|---|
| `index.css` | media queries | toggle, status dots | resize handle, theme picker |
| `Layout.tsx` | — | health surface | — |
| `WorkspaceToolbar.tsx` | — | toggle + overflow + status | theme picker, auto-layout button |
| `GraphView.tsx` | minimap className | fitView wiring, label ellipsis | theme consumer |
| `G6GraphView.tsx` | — | fitView wiring | — |
| `components/themes/*` | — | — | new |
| `ResizableHandle.tsx` | — | — | new |

## Bottom line

Three phases, three commits, three dogfood checks. Each phase ships a
visible improvement that takes ≤2 hours. Each can be reverted without
affecting later or earlier work. After Phase 3 the UI is *materially*
different from where this session started — and the "Graph themes"
work in particular is the kind of differentiated visual move that
makes the workbench memorable.
