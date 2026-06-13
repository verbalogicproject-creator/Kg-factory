/**
 * <NodeStudio> — the studio root component. Mounted by the Hub via
 * StudioPane when studio_id === 'node_studio'.
 *
 * Responsibilities:
 * 1. bootstrap() — idempotent register_kinds + register_studio (AC-S0-01).
 * 2. Emit node_studio.studio_ready once on first mount (AC-S0-08).
 * 3. Provide bindings (AC-S0-03..07) via useNodeStudioBindings.
 * 4. Debounced state-push to /api/atlas/studio_state (AC-S0-12 integration).
 * 5. Wrap handlers in try/catch → recordError (AC-S0-13 integration).
 * 6. Render Canvas + AddNodeDialog + NodeEditor + key bindings.
 */

import {
  applyEdgeChanges,
  applyNodeChanges,
  type Edge,
  type EdgeChange,
  type Node,
  type NodeChange,
} from '@xyflow/react';
import type { CanvasNodeData } from './canvas/viewport';
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  type KeyboardEvent as ReactKeyboardEvent,
} from 'react';
import { Canvas } from './canvas/Canvas';
import { useCanvasState } from './canvas/viewport';
// CanvasNodeData re-imported above; this comment kept as a marker if the
// type ever moves under hooks/.
import { AddNodeDialog } from './nodes/add-node-dialog';
import { NodeEditor } from './nodes/node-editor';
import { useNodeStudioBindings } from './hooks/use-node-studio-bindings';
import { bootstrap } from './bootstrap';
import {
  StudioEmitter,
  makeDebouncedStatePusher,
  type SagClient,
} from './sag-adapter';
import { STUDIO_ID } from './manifest';

export interface NodeStudioProps {
  client: SagClient;
  session_id: string;
}

export function NodeStudio({ client, session_id }: NodeStudioProps) {
  const canvas = useCanvasState();
  const emitter = useMemo(() => new StudioEmitter(client, session_id), [
    client,
    session_id,
  ]);
  const rawBindings = useNodeStudioBindings(emitter, canvas);

  // ─── Error-reporting wrapper ─────────────────────────────────────────
  // Wraps each binding so an interaction error lands as a SAG-recorded
  // fact (POST /api/atlas/errors) before re-throwing. AC-S0-13's dedup
  // path is exercised by repeat failures (e.g. user mashes the same bad
  // input).
  const reportError = useCallback(
    (error_type: string, e: unknown) => {
      const message = e instanceof Error ? e.message : String(e);
      const stack_trace = e instanceof Error ? e.stack ?? '' : '';
      client
        .recordError({
          error_type,
          message,
          studio_id: STUDIO_ID,
          session_id,
          stack_trace,
        })
        .catch((postErr: unknown) => {
          // eslint-disable-next-line no-console
          console.warn('[node-studio] recordError failed', postErr);
        });
    },
    [client, session_id],
  );

  const bindings = useMemo(
    () => ({
      addNode: async (label: string, node_type?: string) => {
        try {
          return await rawBindings.addNode(label, node_type);
        } catch (e) {
          reportError('node_studio.add_node_error', e);
          throw e;
        }
      },
      removeSelectedNodes: async () => {
        try {
          return await rawBindings.removeSelectedNodes();
        } catch (e) {
          reportError('node_studio.remove_node_error', e);
          throw e;
        }
      },
      editNodeField: async (
        node_id: string,
        field: string,
        newValue: unknown,
      ) => {
        try {
          return await rawBindings.editNodeField(node_id, field, newValue);
        } catch (e) {
          reportError('node_studio.edit_node_error', e);
          throw e;
        }
      },
      handleSelectionChange: rawBindings.handleSelectionChange,
      handleConnect: async (
        ...args: Parameters<typeof rawBindings.handleConnect>
      ) => {
        try {
          return await rawBindings.handleConnect(...args);
        } catch (e) {
          reportError('node_studio.connect_error', e);
          throw e;
        }
      },
    }),
    [rawBindings, reportError],
  );

  // ─── Bootstrap + studio_ready (AC-S0-01, AC-S0-08) ────────────────────
  const bootstrappedRef = useRef(false);
  useEffect(() => {
    if (bootstrappedRef.current) return;
    bootstrappedRef.current = true;
    void (async () => {
      try {
        await bootstrap(client);
        await emitter.emit('node_studio.studio_ready', {
          canvas_id: crypto.randomUUID(),
        });
      } catch (e) {
        reportError('node_studio.bootstrap_error', e);
      }
    })();
  }, [client, emitter, reportError]);

  // ─── Debounced state-push (AC-S0-12) ─────────────────────────────────
  const statePusher = useMemo(
    () => makeDebouncedStatePusher(client, STUDIO_ID, session_id, 250),
    [client, session_id],
  );
  useEffect(() => {
    statePusher({
      nodes: canvas.nodes.map((n) => ({
        id: n.id,
        position: n.position,
        node_type: n.data.node_type,
        label: n.data.label,
      })),
      edges: canvas.edges.map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
      })),
      selected: canvas.selectedNodeIds,
    });
  }, [canvas.nodes, canvas.edges, canvas.selectedNodeIds, statePusher]);

  // ─── React Flow change handlers (let the library mutate, we observe) ─
  // applyNodeChanges is typed against the generic NodeBase; cast back to
  // Node<CanvasNodeData> because the data field is invariantly that shape
  // (xyflow widens for the helper return but our state is narrower).
  const onNodesChange = useCallback(
    (changes: NodeChange[]) => {
      canvas.setNodes(
        (current) =>
          applyNodeChanges(changes, current) as Node<CanvasNodeData>[],
      );
    },
    [canvas],
  );
  const onEdgesChange = useCallback(
    (changes: EdgeChange[]) => {
      canvas.setEdges(
        (current) => applyEdgeChanges(changes, current) as Edge[],
      );
    },
    [canvas],
  );

  // ─── Delete-key handler ──────────────────────────────────────────────
  const onKeyDown = useCallback(
    (e: ReactKeyboardEvent<HTMLDivElement>) => {
      if (e.key === 'Delete' || e.key === 'Backspace') {
        // Don't steal Backspace from text inputs.
        const tag = (e.target as HTMLElement)?.tagName;
        if (tag === 'INPUT' || tag === 'TEXTAREA') return;
        e.preventDefault();
        void bindings.removeSelectedNodes();
      }
    },
    [bindings],
  );

  const selectedNode =
    canvas.selectedNodeIds.length === 1
      ? canvas.nodes.find((n) => n.id === canvas.selectedNodeIds[0]) ?? null
      : null;

  return (
    <div
      tabIndex={0}
      onKeyDown={onKeyDown}
      style={{
        position: 'relative',
        width: '100%',
        height: '100%',
        outline: 'none',
      }}
    >
      <Canvas
        nodes={canvas.nodes}
        edges={canvas.edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={bindings.handleConnect}
        onSelectionChange={bindings.handleSelectionChange}
      />
      <AddNodeDialog onAdd={bindings.addNode} />
      <NodeEditor
        selectedNode={selectedNode}
        onCommitField={bindings.editNodeField}
      />
    </div>
  );
}
