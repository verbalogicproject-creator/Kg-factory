# Frontend Editing Guide

```yaml
ai_card:
  id: frontend.editing_guide
  kind: editing_guide
  audience: [human, ai_agent]
  status: implemented
  owner_area: frontend
  main_files:
    - frontend/knowledge-graph-factory/components/Layout.tsx
    - frontend/knowledge-graph-factory/index.css
    - frontend/knowledge-graph-factory/services/apiClient.ts
  provides:
    - safe frontend change process
    - mobile shell constraints
    - validation commands
  depends_on:
    - Vite
    - React
    - TypeScript
  safe_edit_points:
    - task workspace content
    - card CSS
    - SDK wrappers
  risk_areas:
    - hidden mobile drawer handle
    - horizontal scroll
    - chat shell utility-class assumptions
    - stale backend DTOs
  graph_rag_entities:
    - EditingGuide
    - ValidationCommand
  last_verified: 2026-06-04
```

## Change Process

For UI edits:

1. Identify the task destination in `Layout.tsx`.
2. Keep backend calls inside `apiClient.ts`.
3. Keep shared shapes in `types.ts`.
4. Update CSS with mobile first behavior, then desktop overrides.
5. Run TypeScript and a production build.

## Mobile Constraints

- Bottom task nav must keep 44px or larger touch targets.
- The inspector must not auto-open on ordinary task clicks.
- The closed inspector must leave a visible handle.
- Long provider/model/database strings must wrap safely.
- Avoid nested cards; cards should be task containers.

## Validation

```sh
cd frontend/knowledge-graph-factory
node node_modules/typescript/bin/tsc --noEmit
npm run build
```

For screenshot mode:

```sh
bash start-frontend.sh --screenshot
```

