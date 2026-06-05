# Frontend Build Checklist

## Files AI Studio Should Generate (14 Total)

### Root Files (5)
- [ ] `package.json` - Dependencies and scripts
- [ ] `vite.config.js` - Dev server + proxy config
- [ ] `tailwind.config.js` - Custom colors
- [ ] `postcss.config.js` - CSS processing
- [ ] `index.html` - HTML entry point

### Source Files (9)

#### Main (3)
- [ ] `src/main.jsx` - React entry point
- [ ] `src/App.jsx` - Root component
- [ ] `src/index.css` - Global styles + Tailwind

#### API Layer (2)
- [ ] `src/api/client.js` - Axios HTTP client
- [ ] `src/api/websocket.js` - WebSocket connection (optional)

#### Components (4)
- [ ] `src/components/Layout.jsx` - App structure
- [ ] `src/components/GraphView.jsx` ⭐ - ReactFlow visualization
- [ ] `src/components/ChatPanel.jsx` ⭐ - Collaboration UI
- [ ] `src/components/DetailPanel.jsx` - Node/edge details

#### Utils (1)
- [ ] `src/utils/colors.js` - Node type color mapping

---

## Verification Commands

### After Files Created

```bash
# Check all files exist
cd /home/eyal/Documents/NLKE/kg-factory/frontend

# Root files
ls package.json vite.config.js tailwind.config.js postcss.config.js index.html

# Src structure
ls src/main.jsx src/App.jsx src/index.css
ls src/api/client.js
ls src/components/*.jsx
ls src/utils/colors.js
```

### Install & Test

```bash
# Install dependencies
npm install

# Start dev server
npm run dev
# Should start on http://localhost:5173

# Build (optional)
npm run build
```

---

## Quick Validation Tests

### Test 1: Backend Connection
Open browser console at http://localhost:5173 and run:
```javascript
fetch('/api/health').then(r => r.json()).then(console.log)
// Should show: { status: "healthy", nodes: 71, edges: 199 }
```

### Test 2: Nodes Loading
```javascript
fetch('/api/nodes?limit=5').then(r => r.json()).then(console.log)
// Should show: { total: 71, nodes: [...] }
```

### Test 3: Graph Rendering
- Open http://localhost:5173
- Should see nodes (circles/boxes) on left side
- Should see chat panel on right side

### Test 4: Interaction
- Click any node
- Detail panel should appear
- Node should be highlighted

### Test 5: Chat
- Type message in chat input
- Click Send
- Message should appear in chat list

---

## File Size Expectations

```
package.json          ~1 KB
vite.config.js        ~0.5 KB
tailwind.config.js    ~0.5 KB
postcss.config.js     ~0.2 KB
index.html            ~0.5 KB
src/main.jsx          ~0.3 KB
src/App.jsx           ~1 KB
src/index.css         ~0.5 KB
src/api/client.js     ~2 KB
src/components/Layout.jsx         ~3 KB
src/components/GraphView.jsx      ~5 KB ⭐
src/components/ChatPanel.jsx      ~4 KB ⭐
src/components/DetailPanel.jsx    ~3 KB
src/utils/colors.js   ~0.5 KB

Total: ~22 KB of code
node_modules/: ~200 MB (after npm install)
```

---

## Common Issues & Fixes

### Issue: "Cannot find module 'reactflow'"
**Fix:** `npm install`

### Issue: "Failed to fetch /api/health"
**Fix:** Check backend is running: `curl http://localhost:8000/api/health`

### Issue: "CORS error"
**Fix:** Check vite.config.js has proxy configured

### Issue: "Graph not rendering"
**Fix:** Check console for errors, verify ReactFlow CSS imported

### Issue: "All nodes in one spot"
**Fix:** Add simple layout logic (grid or force-directed)

---

## Minimal Working Example

If AI Studio output doesn't work, here's MVP GraphView:

```jsx
import ReactFlow from 'reactflow';
import 'reactflow/dist/style.css';
import { useState, useEffect } from 'react';

export default function GraphView() {
  const [nodes, setNodes] = useState([]);
  const [edges, setEdges] = useState([]);

  useEffect(() => {
    // Fetch nodes
    fetch('/api/nodes?limit=100')
      .then(r => r.json())
      .then(data => {
        const flowNodes = data.nodes.map((n, i) => ({
          id: n.id,
          data: { label: n.name },
          position: { x: (i % 10) * 200, y: Math.floor(i / 10) * 150 },
          style: { background: '#3b82f6', color: '#fff', padding: 10 }
        }));
        setNodes(flowNodes);
      });

    // Fetch edges
    fetch('/api/edges?limit=200')
      .then(r => r.json())
      .then(data => {
        const flowEdges = data.edges.map(e => ({
          id: e.id,
          source: e.from_node,
          target: e.to_node,
          label: e.type
        }));
        setEdges(flowEdges);
      });
  }, []);

  return <ReactFlow nodes={nodes} edges={edges} />;
}
```

---

## Success Metrics

✅ **Basic Success:**
- Frontend starts without errors
- Can see some nodes
- Can click around

✅ **Good Success:**
- All 71 nodes render
- Edges connect correctly
- Chat panel shows messages
- Detail panel works

✅ **Full Success:**
- Graph is interactive
- Colors distinguish node types
- Highlighting works
- Real-time chat works
- WebSocket connected

---

## Timeline Estimates

- **AI Studio Generation:** 5-10 minutes
- **File Creation:** 5 minutes
- **npm install:** 2-3 minutes
- **Testing/Debugging:** 30-60 minutes
- **Total:** ~1 hour to working prototype

---

## Ready to Ship?

When you can do this workflow:
1. ✅ Open http://localhost:5173
2. ✅ See graph with 71 nodes
3. ✅ Click node → detail panel appears
4. ✅ Type in chat → message sends
5. ✅ Run `kg_context.py` → see active node
6. ✅ Run `kg_execute.py msg "test"` → message appears in GUI

**You have a working collaborative knowledge graph workspace!** 🎉

---

**Next:** Give `AI-STUDIO-FRONTEND-PROMPT.md` to AI Studio and watch it build the UI!
