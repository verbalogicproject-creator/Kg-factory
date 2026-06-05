# Backend Collaboration Architecture

```yaml
ai_card:
  id: backend.collaboration
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: backend
  main_files:
    - backend/collaboration.py
    - backend/main.py
    - claude_integration/kg_context.py
    - claude_integration/kg_execute.py
    - frontend/knowledge-graph-factory/components/ChatPanel.tsx
  public_interfaces:
    - /api/context
    - /api/chat
    - /api/chat/claude
    - /api/messages
    - /api/command
    - /ws/collaboration
  provides:
    - current user context
    - persisted messages
    - command queue and execution
    - WebSocket broadcast path
    - Claude helper script integration
  depends_on:
    - SQLite collaboration tables
    - frontend ChatPanel
    - claude_integration scripts
  safe_edit_points:
    - message metadata
    - read/query helpers
    - non-mutating command types
  risk_areas:
    - /api/command mutations
    - trusting selected node context as authorization
    - duplicate message handling
    - stale WebSocket client assumptions
  graph_rag_entities:
    - CollaborationContext
    - Message
    - Command
    - WebSocket
  last_verified: 2026-06-04
```

`collaboration.py` is the persistence and state layer for user/Claude collaboration.

## Flow

1. Frontend selection changes call `/api/context`.
2. User chat calls `/api/chat`.
3. Claude/helper messages call `/api/chat/claude` or use WebSocket response paths.
4. The frontend reads recent messages and listens on `/ws/collaboration`.
5. Claude helper scripts can inspect context and execute graph commands.

## Tables

`CollaborationManager` creates:

- `collaboration_context`
- `collaboration_messages`
- `collaboration_commands`

Messages include sender, text, highlighted nodes, action-required flag, timestamp, and read state.

## Command Boundary

`/api/command` is powerful. It can update/create/delete graph objects through backend command handling. Keep frontend UX oriented around proposals for graph mutation unless explicitly working on Claude integration command flows.

