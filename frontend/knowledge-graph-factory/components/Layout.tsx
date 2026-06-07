import React, { useCallback, useEffect, useMemo, useState } from 'react';
import type { Edge, Node } from 'reactflow';
import GraphView from './GraphView';
import G6GraphView, { isG6RendererEnabled } from './G6GraphView';
import ChatPanel from './ChatPanel';
import ClaudeControlsPanel from './ClaudeControlsPanel';
import ProposalReviewPanel from './ProposalReviewPanel';
import RendererToggle from './RendererToggle';
import ThemePicker from './ThemePicker';
import ResizableHandle from './ResizableHandle';
import AutoLayoutButton from './AutoLayoutButton';
import { BotIcon, XIcon } from './Icons';
import type {
  AiProposal,
  AppContext,
  DetailItem,
  DirectiveRateState,
  GapReport,
  KgDatabasesResponse,
  ProfileInfo,
  RagGenerationProviderStatus,
  RagNlCommandPreview,
  RagPipelineRun,
  RagProject,
  RagProjectsResponse,
  RagProviderStatus,
  RagResult,
  RagRuntimeStatus,
  RagSource,
  RagTemplate,
  StudioMode,
  TaskId,
} from '../types';
import { useDirectiveDispatcher } from '../hooks/useDirectiveDispatcher';
import {
  activateProfile,
  addRagSource,
  fetchDirectiveState,
  setDirectivePause,
  activateKgDatabase,
  activateRagProject,
  analyzeGaps,
  approveAiProposal,
  cancelRagPipelineRun,
  createRagPipelineRun,
  createRagProject,
  fetchAiProposals,
  fetchHealth,
  fetchKgDatabases,
  fetchProfiles,
  fetchRagGenerationProviders,
  fetchRagPipelineRun,
  fetchRagPipelineRunLogs,
  fetchRagPipelineRuns,
  fetchRagProjects,
  fetchRagProviders,
  fetchRagRuntime,
  fetchRagRuntimeLogs,
  fetchRagSources,
  importCookbookProject,
  previewRagNlCommand,
  queryRag,
  rejectAiProposal,
  startRagRuntime,
  stopRagRuntime,
  updateContext,
} from '../services/apiClient';

// StudioMode + TaskId now live in types.ts so the directive dispatcher
// hook can reference them too (Stage 10a).

const modes: Array<{ id: StudioMode; label: string; description: string }> = [
  { id: 'rag-studio', label: 'RAG Studio', description: 'RAG projects, embedders, runtime, and retrieval traces' },
  { id: 'edit', label: 'Edit', description: '2D graph editor' },
  { id: 'explore', label: '3D', description: 'Read-only cluster exploration' },
  { id: 'gaps', label: 'Gaps', description: 'Graph quality and missing links' },
  { id: 'rag', label: 'RAG', description: 'Graph-grounded retrieval' },
  { id: 'workflow', label: 'Workflows', description: 'Templates and TODO levels' },
  { id: 'ai', label: 'AI', description: 'Proposal review queue' },
];

const tasks: Array<{ id: TaskId; mode: StudioMode; label: string; short: string; description: string }> = [
  { id: 'build', mode: 'rag-studio', label: 'Build', short: 'B', description: 'RAG Studio pipeline' },
  { id: 'graph', mode: 'edit', label: 'Graph', short: 'G', description: 'Graph canvas and inspector' },
  { id: 'query', mode: 'rag', label: 'Query', short: 'Q', description: 'Graph-grounded retrieval' },
  { id: 'review', mode: 'ai', label: 'Review', short: 'R', description: 'Proposals and quality gaps' },
  { id: 'more', mode: 'workflow', label: 'More', short: 'M', description: 'Runtime, databases, workflow, settings' },
];

const getTaskForMode = (mode: StudioMode): TaskId => {
  if (mode === 'rag-studio') return 'build';
  if (mode === 'edit' || mode === 'explore') return 'graph';
  if (mode === 'rag') return 'query';
  if (mode === 'ai' || mode === 'gaps') return 'review';
  return 'more';
};

type RagProviderItem = RagProviderStatus['providers'][string];

const Layout: React.FC = () => {
  const [mode, setMode] = useState<StudioMode>('rag-studio');
  const [selectedItem, setSelectedItem] = useState<DetailItem | null>(null);
  const [selectedNodes, setSelectedNodes] = useState<string[]>([]);
  const [highlightNodes, setHighlightNodes] = useState<string[]>([]);
  const [gapReport, setGapReport] = useState<GapReport | null>(null);
  const [ragQuery, setRagQuery] = useState('graph architecture upgrades');
  const [ragResult, setRagResult] = useState<RagResult | null>(null);
  const [proposals, setProposals] = useState<AiProposal[]>([]);
  const [statusText, setStatusText] = useState('KG Studio ready');
  // Live health snapshot — polled every 20s from /api/health. Replaces
  // the vague "KG Studio ready" with concrete signal (node/edge counts +
  // OK/degraded indicator) so the user can see the workbench is alive
  // at a glance.
  const [healthSnapshot, setHealthSnapshot] = useState<{
    ok: boolean;
    nodes?: number;
    edges?: number;
    err?: string;
  }>({ ok: true });
  const [reloadKey, setReloadKey] = useState(0);
  const [isPanelOpen, setIsPanelOpen] = useState(false);
  const [isChatOpen, setIsChatOpen] = useState(false);
  const [ragProjects, setRagProjects] = useState<RagProjectsResponse | null>(null);
  const [activeRagProject, setActiveRagProject] = useState<RagProject | null>(null);
  const [kgDatabases, setKgDatabases] = useState<KgDatabasesResponse | null>(null);
  const [ragProviders, setRagProviders] = useState<RagProviderStatus | null>(null);
  const [generationProviders, setGenerationProviders] = useState<RagGenerationProviderStatus | null>(null);
  const [ragRuntime, setRagRuntime] = useState<RagRuntimeStatus | null>(null);
  const [runtimeLogs, setRuntimeLogs] = useState<Record<string, string[]>>({});
  const [ragSources, setRagSources] = useState<RagSource[]>([]);
  const [pipelineRuns, setPipelineRuns] = useState<RagPipelineRun[]>([]);
  const [pipelineLogs, setPipelineLogs] = useState<Record<string, string[]>>({});
  const [nlPreview, setNlPreview] = useState<RagNlCommandPreview | null>(null);
  const [studioQuery, setStudioQuery] = useState('graph architecture upgrades');
  const [studioProvider, setStudioProvider] = useState<string>('onnx_minilm');
  const [extractionProvider, setExtractionProvider] = useState<string>('gemini');
  const [sourceTitle, setSourceTitle] = useState('Architecture notes');
  const [sourceContent, setSourceContent] = useState('');
  const [sourcePath, setSourcePath] = useState('');
  const [sourceMode, setSourceMode] = useState<'text' | 'path'>('text');
  const [chunkSize, setChunkSize] = useState(1200);
  const [chunkOverlap, setChunkOverlap] = useState(150);
  const [nlIntent, setNlIntent] = useState('Run a deep NLKE pass with the selected embedder');
  const [studioResult, setStudioResult] = useState<RagResult | null>(null);
  const [context, setContext] = useState<AppContext>({
    active_node: null,
    selected_nodes: [],
    view_mode: 'graph',
  });
  // Stage 6: SAG Context Visibility Profiles. The active profile shapes
  // what context fields the agent receives via envelope filtering, and
  // (Stage 8) what command types it may propose.
  const [activeProfile, setActiveProfile] = useState<string>('default');
  const [availableProfiles, setAvailableProfiles] = useState<ProfileInfo[]>([]);

  // Stage 10a/b: UI directive subsystem state + agent key for auth-gated reads.
  // The key lives in localStorage so users only paste it once. Used by
  // ProposalReviewPanel + ClaudeControlsPanel + any future auth-gated UI.
  const [sagAgentKey, setSagAgentKey] = useState<string>(() =>
    typeof window !== 'undefined'
      ? localStorage.getItem('sag-agent-key') ?? ''
      : '',
  );
  const [isControlsOpen, setIsControlsOpen] = useState(false);
  const persistAgentKey = useCallback((next: string) => {
    setSagAgentKey(next);
    try {
      if (next) localStorage.setItem('sag-agent-key', next);
      else localStorage.removeItem('sag-agent-key');
    } catch {
      /* private-mode etc */
    }
  }, []);
  const [directiveState, setDirectiveState] = useState<DirectiveRateState | null>(null);
  const [driving, setDriving] = useState<{
    directive_type: string;
    agent_id: string;
  } | null>(null);
  const drivingTimerRef = React.useRef<number | null>(null);
  const [isReviewDockOpen, setReviewDockOpen] = useState(true);

  // Wire dispatcher → state setters. Flash effect: write a CSS class
  // onto the matched element for 600ms; light the "Claude driving"
  // badge for 5s on every action.
  useDirectiveDispatcher(
    {
      setMode,
      setSelectedNodes,
      setIsPanelOpen,
      setIsChatOpen,
      setReviewDockOpen,
      // fitToNodeIds / centerOnSelection are React-Flow specific —
      // GraphView owns the instance. For 10a we leave them undefined
      // (canvas scrolling falls back to mode-switch + manual). 10b can
      // expose a ref via context for a tight integration.
    },
    {
      onPauseChanged: (paused) => {
        setDirectiveState((prev) => prev ? { ...prev, paused } : prev);
      },
      onActed: (selector, payload) => {
        // Commit 12: WS race-on-load catchup runs inside the dispatcher.
        // Passing sagAgentKey enables the /api/events?since_sequence=N
        // backfill — without it, directives queued during initial load
        // are silently dropped.
        // Flash
        if (selector) {
          try {
            const el = document.querySelector(selector);
            if (el) {
              el.classList.add('kg-directive-flash');
              window.setTimeout(
                () => el.classList.remove('kg-directive-flash'),
                700,
              );
            }
          } catch {
            /* selector errors are non-fatal */
          }
        }
        // Badge: light + extend 5s window
        setDriving(payload);
        if (drivingTimerRef.current) {
          window.clearTimeout(drivingTimerRef.current);
        }
        drivingTimerRef.current = window.setTimeout(
          () => setDriving(null),
          5000,
        );
      },
    },
    sagAgentKey || undefined,
  );

  // Refresh directive state on mount + when pause toggled.
  useEffect(() => {
    fetchDirectiveState().then(setDirectiveState).catch(() => {});
  }, []);

  // Live /api/health probe: surfaces backend status in the topbar.
  // 20s interval is generous — health is cheap (one SQLite SELECT) but
  // we don't need sub-second freshness for "is the workbench alive".
  useEffect(() => {
    let cancelled = false;
    const tick = async () => {
      try {
        const h: any = await fetchHealth();
        if (cancelled) return;
        setHealthSnapshot({
          ok: h?.status === 'healthy',
          nodes: typeof h?.nodes === 'number' ? h.nodes : undefined,
          edges: typeof h?.edges === 'number' ? h.edges : undefined,
        });
      } catch (e: any) {
        if (cancelled) return;
        setHealthSnapshot({ ok: false, err: e?.message ?? 'unreachable' });
      }
    };
    tick();
    const id = window.setInterval(tick, 20000);
    return () => { cancelled = true; window.clearInterval(id); };
  }, []);

  // Commit 10: directive-aware canvas resize.
  //
  // The G6 topology canvas (Commit 11) needs to know when its container
  // dimensions change so it can call `graph.changeSize()` + re-fit.
  // CSS transitions on panels are ~250-300ms, so we fire the event
  // AFTER the transition settles to avoid resizing into a stale
  // intermediate size.
  //
  // Sources that change the canvas footprint:
  //   * mode  — switching tabs swaps the whole workspace
  //   * isPanelOpen — side detail panel
  //   * isChatOpen — bottom command sheet
  //   * isReviewDockOpen — right review dock
  //   * window resize — host viewport change
  //
  // Listening on this single event means the canvas only subscribes
  // once — no need to know about every individual layout state.
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const timer = window.setTimeout(() => {
      window.dispatchEvent(new CustomEvent('kg-canvas-resize'));
    }, 350);
    return () => window.clearTimeout(timer);
  }, [mode, isPanelOpen, isChatOpen, isReviewDockOpen]);

  // Mirror native window resize → kg-canvas-resize, debounced 150ms so
  // a drag-resize doesn't fire 60 times. Phones rotate too; this is
  // the load-bearing path on Android.
  useEffect(() => {
    if (typeof window === 'undefined') return;
    let timer: number | null = null;
    const onResize = () => {
      if (timer) window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        window.dispatchEvent(new CustomEvent('kg-canvas-resize'));
      }, 150);
    };
    window.addEventListener('resize', onResize);
    window.addEventListener('orientationchange', onResize);
    return () => {
      window.removeEventListener('resize', onResize);
      window.removeEventListener('orientationchange', onResize);
      if (timer) window.clearTimeout(timer);
    };
  }, []);

  const togglePause = useCallback(async () => {
    const next = !(directiveState?.paused ?? false);
    try {
      const updated = await setDirectivePause(next);
      setDirectiveState(updated);
    } catch (err) {
      console.error('failed to toggle pause', err);
    }
  }, [directiveState?.paused]);

  const pendingCount = useMemo(
    () => proposals.filter((proposal) => proposal.status === 'pending').length,
    [proposals]
  );
  const activeTask = getTaskForMode(mode);

  const syncContext = useCallback((next: AppContext) => {
    setContext(next);
    updateContext(next).catch((error) => console.error('Failed to update context', error));
  }, []);

  const refreshProposals = useCallback(async () => {
    const next = await fetchAiProposals();
    setProposals(next);
  }, []);

  const refreshProjectPipeline = useCallback(async (projectId: string) => {
    const [sourcesResponse, runsResponse] = await Promise.all([
      fetchRagSources(projectId).catch(() => ({ sources: [] })),
      fetchRagPipelineRuns(projectId).catch(() => ({ runs: [] })),
    ]);
    setRagSources(sourcesResponse.sources);
    setPipelineRuns(runsResponse.runs);
    const latest = runsResponse.runs[0];
    if (latest) {
      const logs = await fetchRagPipelineRunLogs(latest.id).catch(() => ({ logs: [] }));
      setPipelineLogs((value) => ({ ...value, [latest.id]: logs.logs }));
    }
  }, []);

  useEffect(() => {
    refreshProposals().catch((error) => console.error('Failed to load proposals', error));
  }, [refreshProposals]);

  const refreshRagStudio = useCallback(async () => {
    const [projects, databases, providers, generation, runtime] = await Promise.all([
      fetchRagProjects(),
      fetchKgDatabases(),
      fetchRagProviders(),
      fetchRagGenerationProviders(),
      fetchRagRuntime(),
    ]);
    setRagProjects(projects);
    setKgDatabases(databases);
    setRagProviders(providers);
    setGenerationProviders(generation);
    setRagRuntime(runtime);
    setStudioProvider((current) => (
      providers.providers[current] ? current : providers.selected || 'onnx_minilm'
    ));
    setExtractionProvider((current) => (
      generation.providers[current] ? current : generation.selected || 'gemini'
    ));
    const active = projects.projects.find((project) => project.id === projects.active_project)
      || projects.projects.find((project) => project.id === 'bundle_openai_cookbook')
      || projects.projects[0]
      || null;
    setActiveRagProject(active);
    if (active?.kind === 'bundle') {
      await refreshProjectPipeline(active.id);
    } else {
      setRagSources([]);
      setPipelineRuns([]);
    }
  }, [refreshProjectPipeline]);

  useEffect(() => {
    refreshRagStudio().catch((error) => console.error('Failed to load RAG Studio', error));
  }, [refreshRagStudio]);

  // Stage 6: load available Context Visibility Profiles on mount.
  useEffect(() => {
    fetchProfiles()
      .then((response) => {
        setActiveProfile(response.active_profile);
        setAvailableProfiles(response.available_profiles);
      })
      .catch((error) => console.error('Failed to load SAG profiles:', error));
  }, []);

  // Escape-to-close for the chat sheet — defensive UX against mobile
  // browsers where the URL bar may occlude the corner X button.
  useEffect(() => {
    if (!isChatOpen) return undefined;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIsChatOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isChatOpen]);

  useEffect(() => {
    const activeRun = pipelineRuns.find((run) => run.status === 'queued' || run.status === 'running');
    if (!activeRun || !activeRagProject) {
      return undefined;
    }
    const interval = window.setInterval(async () => {
      const nextRun = await fetchRagPipelineRun(activeRun.id).catch(() => null);
      const logs = await fetchRagPipelineRunLogs(activeRun.id).catch(() => ({ logs: [] }));
      if (nextRun) {
        setPipelineRuns((runs) => runs.map((run) => (run.id === nextRun.id ? nextRun : run)));
      }
      setPipelineLogs((value) => ({ ...value, [activeRun.id]: logs.logs }));
      if (nextRun?.status === 'completed' || nextRun?.status === 'failed' || nextRun?.status === 'cancelled') {
        refreshProjectPipeline(activeRagProject.id).catch((error) => console.error('Failed to refresh pipeline', error));
        refreshProposals().catch((error) => console.error('Failed to refresh proposals', error));
      }
    }, 1800);
    return () => window.clearInterval(interval);
  }, [activeRagProject, pipelineRuns, refreshProjectPipeline, refreshProposals]);

  const handleElementClick = useCallback((element: Node | Edge, type: 'node' | 'edge') => {
    const itemData = type === 'node' ? element.data.nodeData : element.data.edgeData;
    setSelectedItem({ type, data: itemData });
    // Drawer no longer auto-opens on every click — Phase 1 made the
    // center-bottom pull tab discoverable enough that the user can open
    // the inspector deliberately. Selection state still updates so the
    // drawer reflects the latest pick whenever it does get opened.

    if (type === 'node') {
      const nextSelectedNodes = selectedNodes.includes(element.id)
        ? selectedNodes.filter((nodeId) => nodeId !== element.id)
        : [...selectedNodes, element.id];
      const next = {
        active_node: nextSelectedNodes[nextSelectedNodes.length - 1] ?? null,
        selected_nodes: nextSelectedNodes,
        view_mode: 'graph' as const,
      };
      setSelectedNodes(nextSelectedNodes);
      syncContext(next);
    }
  }, [selectedNodes, syncContext]);

  const handlePaneClick = useCallback(() => {
    setSelectedItem(null);
    setSelectedNodes([]);
    syncContext({ active_node: null, selected_nodes: [], view_mode: 'graph' });
  }, [syncContext]);

  const handleSelectionChange = useCallback((nodeIds: string[]) => {
    if (nodeIds.length <= 1) {
      return;
    }
    setSelectedNodes(nodeIds);
    syncContext({
      active_node: nodeIds[0] ?? null,
      selected_nodes: nodeIds,
      view_mode: 'graph',
    });
  }, [syncContext]);

  const runGapAnalysis = async () => {
    setStatusText('Analyzing graph gaps...');
    const report = await analyzeGaps(24);
    setGapReport(report);
    setMode('ai');
    setIsPanelOpen(false);
    setStatusText(`Found ${report.summary.gaps} graph gaps`);
  };

  const runRagQuery = async () => {
    if (!ragQuery.trim()) return;
    setStatusText('Running graph RAG query...');
    const result = await queryRag(ragQuery.trim(), 8);
    setRagResult(result);
    setMode('rag');
    setIsPanelOpen(false);
    setHighlightNodes(result.citations.map((citation) => citation.id));
    setStatusText(`RAG matched ${result.coverage.matched_nodes} nodes`);
  };

  const runStudioQuery = async () => {
    if (!studioQuery.trim()) return;
    setStatusText('Running RAG Studio query...');
    const result = await queryRag(studioQuery.trim(), 8, studioProvider);
    setStudioResult(result);
    setHighlightNodes(result.citations.filter((citation) => citation.kind === 'node').map((citation) => citation.id));
    setStatusText(`RAG Studio matched ${result.coverage.matched_nodes} nodes with ${result.coverage.embedding_backend}`);
  };

  const createStudioProject = async (template: RagTemplate) => {
    const project = await createRagProject(`${template.name} Draft`, template.id);
    setActiveRagProject(project);
    await refreshRagStudio();
    setStatusText(`Created ${project.name}`);
  };

  const loadStudioProject = async (project: RagProject) => {
    await activateRagProject(project.id);
    setActiveRagProject(project);
    setStatusText(`Loaded ${project.name}`);
    if (project.database_id) {
      await activateKgDatabase(project.database_id);
      setReloadKey((value) => value + 1);
    }
    await refreshRagStudio();
  };

  const addStudioSource = async () => {
    if (!activeRagProject) return;
    setStatusText('Adding source...');
    await addRagSource(activeRagProject.id, {
      title: sourceTitle,
      source_type: sourceMode,
      content: sourceMode === 'text' ? sourceContent : undefined,
      path: sourceMode === 'path' ? sourcePath : undefined,
    });
    setSourceContent('');
    await refreshProjectPipeline(activeRagProject.id);
    await refreshRagStudio();
    setStatusText('Source added');
  };

  const startStudioPipeline = async (configOverride: Record<string, unknown> = {}) => {
    if (!activeRagProject) return;
    setStatusText('Starting NLKE pipeline...');
    const run = await createRagPipelineRun(activeRagProject.id, {
      embedding_provider: studioProvider,
      extraction_provider: extractionProvider,
      chunk_size: chunkSize,
      chunk_overlap: chunkOverlap,
      apply_policy: 'review_then_apply',
      ...configOverride,
    });
    setPipelineRuns((runs) => [run, ...runs.filter((item) => item.id !== run.id)]);
    setStatusText(`Pipeline ${run.id} queued`);
  };

  const cancelStudioPipeline = async (runId: string) => {
    setStatusText('Cancelling pipeline...');
    const run = await cancelRagPipelineRun(runId);
    setPipelineRuns((runs) => runs.map((item) => (item.id === run.id ? run : item)));
    setStatusText('Pipeline cancel requested');
  };

  const previewStudioIntent = async () => {
    if (!activeRagProject || !nlIntent.trim()) return;
    setStatusText('Previewing NL command...');
    const preview = await previewRagNlCommand(activeRagProject.id, nlIntent.trim());
    setNlPreview(preview);
    if (typeof preview.config.embedding_provider === 'string') {
      setStudioProvider(preview.config.embedding_provider);
    }
    if (typeof preview.config.extraction_provider === 'string') {
      setExtractionProvider(preview.config.extraction_provider);
    }
    if (typeof preview.config.chunk_size === 'number') {
      setChunkSize(preview.config.chunk_size);
    }
    if (typeof preview.config.chunk_overlap === 'number') {
      setChunkOverlap(preview.config.chunk_overlap);
    }
    setStatusText('NL command preview ready');
  };

  const importCookbook = async () => {
    setStatusText('Importing Cookbook bundle...');
    const result = await importCookbookProject();
    setActiveRagProject(result.project);
    await activateRagProject(result.project.id);
    await refreshRagStudio();
    setStatusText(`Imported ${result.imported_sources} Cookbook source chunks`);
  };

  const runRuntimeAction = async (profileId: string, action: 'start' | 'stop') => {
    setStatusText(`${action === 'start' ? 'Starting' : 'Stopping'} ${profileId}...`);
    if (action === 'start') {
      await startRagRuntime(profileId);
    } else {
      await stopRagRuntime(profileId);
    }
    const runtime = await fetchRagRuntime();
    setRagRuntime(runtime);
    const logs = await fetchRagRuntimeLogs(profileId).catch(() => ({ logs: [] }));
    setRuntimeLogs((value) => ({ ...value, [profileId]: logs.logs }));
    setStatusText(`${profileId} ${action === 'start' ? 'started' : 'stopped'}`);
  };

  const reviewProposal = async (proposalId: string, decision: 'approve' | 'reject') => {
    setStatusText(`${decision === 'approve' ? 'Approving' : 'Rejecting'} proposal...`);
    if (decision === 'approve') {
      await approveAiProposal(proposalId);
      setReloadKey((value) => value + 1);
    } else {
      await rejectAiProposal(proposalId);
    }
    await refreshProposals();
    setStatusText(`Proposal ${decision}d`);
  };

  return (
    <main className={`kg-shell kg-shell--${activeTask}`}>
      <TaskNavigation
        activeTask={activeTask}
        pendingCount={pendingCount}
        onSelect={(task) => {
          setMode(task.mode);
          setIsPanelOpen(false);
        }}
      />

      <header className="kg-topbar">
        <div>
          <p className="kg-kicker">NLKE graph intelligence workspace</p>
          <h1>{tasks.find((task) => task.id === activeTask)?.label ?? 'KG Factory'}</h1>
          <small className="kg-status-line">
            <span
              className={`kg-status-dot ${healthSnapshot.ok ? 'is-ok' : 'is-degraded'}`}
              aria-label={healthSnapshot.ok ? 'Backend healthy' : 'Backend unreachable'}
            />
            {healthSnapshot.ok && healthSnapshot.nodes !== undefined ? (
              <span className="kg-status-counts">
                {healthSnapshot.nodes} nodes · {healthSnapshot.edges} edges
              </span>
            ) : (
              <span className="kg-status-counts">
                {healthSnapshot.err ?? 'connecting…'}
              </span>
            )}
            <span className="kg-status-divider">·</span>
            <span className="kg-status-text">{statusText}</span>
          </small>
        </div>
        <div className="kg-top-actions">
          {/* Renderer engine picker — first in the strip so it's
           * discoverable without scrolling. View-affecting controls
           * belong before secondary actions. */}
          <RendererToggle />
          {/* Graph theme picker — orthogonal axis to the renderer.
           * Engine = which canvas library; theme = which visual language.
           * Phase 3 of the frontend touchup plan. */}
          <ThemePicker />
          {/* Auto-layout — rebalances node positions using dagre
           * (React Flow) or G6's force algo. Source-data positions
           * are not topology-aware; this is the biggest single fix
           * for "the visualizer's layout isn't right." */}
          <AutoLayoutButton />
          {/* Stage 6: SAG Context Visibility Profile selector. */}
          <label
            style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', fontSize: '12px' }}
            title={
              availableProfiles.find((p) => p.name === activeProfile)?.description ??
              'Active context visibility profile'
            }
          >
            <span style={{ opacity: 0.7 }}>Profile</span>
            <select
              value={activeProfile}
              onChange={async (e) => {
                const next = e.target.value;
                try {
                  const resp = await activateProfile(next);
                  setActiveProfile(resp.active_profile);
                  setStatusText(`Profile: ${resp.active_profile} (was ${resp.previous})`);
                } catch (err) {
                  console.error('Failed to activate profile:', err);
                }
              }}
              style={{
                background: '#1f2937',
                color: '#fff',
                border: '1px solid #374151',
                padding: '4px 8px',
                borderRadius: '4px',
              }}
            >
              {availableProfiles.map((profile) => (
                <option
                  key={profile.name}
                  value={profile.name}
                  title={profile.description}
                >
                  {profile.name}
                </option>
              ))}
            </select>
          </label>

          {/* Stage 10b: paste your bootstrap key (kept in localStorage) */}
          <input
            type="password"
            className="kg-agent-key-input"
            placeholder="paste agent key…"
            value={sagAgentKey}
            onChange={(e) => persistAgentKey(e.target.value.trim())}
            title="SAG bootstrap key — read from backend/.sag-bootstrap-key"
          />
          <button
            type="button"
            className={`kg-controls-button ${isControlsOpen ? 'is-open' : ''}`}
            onClick={() => setIsControlsOpen((v) => !v)}
          >
            {isControlsOpen ? '× Controls' : '⚙ Controls'}
          </button>
          {/* Stage 10a: pause directives + Claude-driving badge */}
          <button
            type="button"
            className={`kg-directive-pause ${directiveState?.paused ? 'is-paused' : ''}`}
            onClick={togglePause}
            title={
              directiveState?.paused
                ? 'Claude UI directives paused — click to resume'
                : 'Pause Claude UI directives'
            }
          >
            {directiveState?.paused ? '▶ Resume directives' : '⏸ Pause directives'}
          </button>
          {driving && (
            <span
              className="kg-directive-badge"
              title={`${driving.agent_id} → ${driving.directive_type}`}
            >
              ● Claude driving
            </span>
          )}
          <button
            type="button"
            onClick={() => {
              runGapAnalysis();
            }}
          >
            Gaps
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('ai');
              setIsPanelOpen(false);
            }}
          >
            Review {pendingCount}
          </button>
        </div>
      </header>

      <section className="kg-workspace">
        <div className="kg-canvas">
          {mode === 'rag-studio' ? (
            <RagStudio
              projects={ragProjects}
              activeProject={activeRagProject}
              databases={kgDatabases}
              providers={ragProviders}
              generationProviders={generationProviders}
              runtime={ragRuntime}
              runtimeLogs={runtimeLogs}
              sources={ragSources}
              runs={pipelineRuns}
              pipelineLogs={pipelineLogs}
              nlPreview={nlPreview}
              query={studioQuery}
              provider={studioProvider}
              extractionProvider={extractionProvider}
              sourceTitle={sourceTitle}
              sourceContent={sourceContent}
              sourcePath={sourcePath}
              sourceMode={sourceMode}
              chunkSize={chunkSize}
              chunkOverlap={chunkOverlap}
              nlIntent={nlIntent}
              result={studioResult}
              onQueryChange={setStudioQuery}
              onProviderChange={setStudioProvider}
              onExtractionProviderChange={setExtractionProvider}
              onSourceTitleChange={setSourceTitle}
              onSourceContentChange={setSourceContent}
              onSourcePathChange={setSourcePath}
              onSourceModeChange={setSourceMode}
              onChunkSizeChange={setChunkSize}
              onChunkOverlapChange={setChunkOverlap}
              onNlIntentChange={setNlIntent}
              onRunQuery={runStudioQuery}
              onCreateProject={createStudioProject}
              onLoadProject={loadStudioProject}
              onAddSource={addStudioSource}
              onStartPipeline={startStudioPipeline}
              onCancelPipeline={cancelStudioPipeline}
              onPreviewIntent={previewStudioIntent}
              onImportCookbook={importCookbook}
              onRefresh={refreshRagStudio}
              onRuntimeAction={runRuntimeAction}
            />
          ) : mode === 'explore' ? (
            <Explore3DPreview selectedCount={selectedNodes.length} />
          ) : mode === 'workflow' ? (
            <MoreWorkspace
              databases={kgDatabases}
              runtime={ragRuntime}
              activeProject={activeRagProject}
              onRuntimeAction={runRuntimeAction}
              onOpenGaps={() => {
                setMode('ai');
                setIsPanelOpen(false);
              }}
              onOpenExplore={() => {
                setMode('explore');
                setIsPanelOpen(false);
              }}
            />
          ) : mode === 'rag' ? (
            <QueryWorkspace
              query={ragQuery}
              result={ragResult}
              onQueryChange={setRagQuery}
              onRun={runRagQuery}
            />
          ) : mode === 'ai' || mode === 'gaps' ? (
            <ReviewWorkspace
              proposals={proposals}
              gapReport={gapReport}
              onReview={reviewProposal}
              onRefresh={refreshProposals}
              onRunGaps={runGapAnalysis}
            />
          ) : isG6RendererEnabled() ? (
            <G6GraphView
              key={`g6-${reloadKey}`}
              reloadKey={reloadKey}
              onElementClick={handleElementClick as (element: unknown, type: 'node' | 'edge') => void}
              onPaneClick={handlePaneClick}
              highlightNodes={highlightNodes}
              selectedNodes={selectedNodes}
              onSelectionChange={handleSelectionChange}
            />
          ) : (
            <GraphView
              key={`graph-${reloadKey}`}
              reloadKey={reloadKey}
              onElementClick={handleElementClick}
              onPaneClick={handlePaneClick}
              highlightNodes={highlightNodes}
              selectedNodes={selectedNodes}
              onSelectionChange={handleSelectionChange}
            />
          )}
        </div>

        <aside className={`kg-panel ${isPanelOpen ? 'kg-panel--open' : ''}`} aria-label="Task inspector">
          <ResizableHandle />
          <button
            type="button"
            className="kg-panel-tab"
            onClick={() => setIsPanelOpen((value) => !value)}
            aria-expanded={isPanelOpen}
            aria-label={isPanelOpen ? 'Close details drawer' : 'Open details drawer'}
          >
            {isPanelOpen ? 'Close' : 'Details'}
          </button>
          <PanelHeader
            mode={mode}
            statusText={statusText}
            selectedCount={selectedNodes.length}
            onClose={() => setIsPanelOpen(false)}
          />
          {mode === 'edit' && (
            <GraphInspector item={selectedItem} selectedNodes={selectedNodes} />
          )}
          {mode === 'rag-studio' && (
            <RagStudioDrawer
              providers={ragProviders}
              runtime={ragRuntime}
              activeProject={activeRagProject}
            />
          )}
          {mode === 'explore' && (
            <ExplorePanel />
          )}
          {mode === 'gaps' && (
            <GapsPanel report={gapReport} onRun={runGapAnalysis} />
          )}
          {mode === 'rag' && (
            <RagPanel
              query={ragQuery}
              result={ragResult}
              onQueryChange={setRagQuery}
              onRun={runRagQuery}
            />
          )}
          {mode === 'workflow' && (
            <WorkflowPanel />
          )}
          {mode === 'ai' && (
            <AiPanel proposals={proposals} onReview={reviewProposal} onRefresh={refreshProposals} />
          )}
        </aside>
      </section>

      <button
        type="button"
        className="kg-command-button"
        onClick={() => setIsChatOpen(true)}
        aria-label="Open command chat"
      >
        <BotIcon aria-hidden="true" />
        <span>Command</span>
      </button>

      {/* Backdrop — tap-to-close. Sits behind the sheet (z-index 44) so the
          sheet (z-index 45) stays interactive. Mobile-defensive: even if
          the URL bar covers the corner X button, tapping the visible
          canvas area above the chat dismisses it. */}
      {isChatOpen && (
        <div
          className="kg-command-backdrop"
          onClick={() => setIsChatOpen(false)}
          aria-hidden="true"
        />
      )}
      <section className={`kg-command-sheet ${isChatOpen ? 'kg-command-sheet--open' : ''}`} aria-label="Assistant chat">
        <div className="kg-command-header">
          <div>
            <p className="kg-kicker">Command sheet</p>
            <h2>Assistant</h2>
          </div>
          <button
            type="button"
            className="kg-command-close"
            onClick={() => setIsChatOpen(false)}
            aria-label="Close command chat"
          >
            <XIcon aria-hidden="true" />
            <span>Close</span>
          </button>
        </div>
        <ChatPanel context={context} onHighlightNodes={setHighlightNodes} />
      </section>

      {/* Stage 9: SAG ProposalReviewPanel. Floating bottom-right dock,
          self-hides when no proposals are pending — so it costs zero
          visual space until an agent posts a /api/command.
          Stage 10a: controlled `open` so the dispatcher's
          `open_review_dock` directive can expand it on demand.
          Stage 10b: agentKey passed for auth on /commands/pending. */}
      <ProposalReviewPanel
        open={isReviewDockOpen}
        onOpenChange={setReviewDockOpen}
        agentKey={sagAgentKey || undefined}
      />

      {/* Stage 10b: Claude Controls — runtime config panel. Slides in
          from the right when toggled. Auth-gated (needs agentKey). */}
      {isControlsOpen && (
        <aside className="kg-controls-sheet" aria-label="Claude Controls">
          <header className="kg-controls-sheet-header">
            <h2>Claude Controls</h2>
            <button
              type="button"
              onClick={() => setIsControlsOpen(false)}
              className="kg-controls-close"
              aria-label="Close controls"
            >
              ×
            </button>
          </header>
          <ClaudeControlsPanel
            agentKey={sagAgentKey || undefined}
            onAgentKeyChange={persistAgentKey}
          />
        </aside>
      )}
    </main>
  );
};

const TaskNavigation: React.FC<{
  activeTask: TaskId;
  pendingCount: number;
  onSelect: (task: typeof tasks[number]) => void;
}> = ({ activeTask, pendingCount, onSelect }) => (
  <nav className="kg-task-nav" aria-label="Core tasks">
    {tasks.map((task) => (
      <button
        key={task.id}
        type="button"
        className={activeTask === task.id ? 'active' : ''}
        onClick={() => onSelect(task)}
        title={task.description}
      >
        <span aria-hidden="true">{task.short}</span>
        <strong>{task.label}</strong>
        {task.id === 'review' && pendingCount > 0 && <em>{pendingCount}</em>}
      </button>
    ))}
  </nav>
);

const PanelHeader: React.FC<{
  mode: StudioMode;
  statusText: string;
  selectedCount: number;
  onClose: () => void;
}> = ({ mode, statusText, selectedCount, onClose }) => (
  <div className="kg-panel-header">
    <div>
      <p>{modes.find((item) => item.id === mode)?.description}</p>
      <h2>{modes.find((item) => item.id === mode)?.label}</h2>
    </div>
    <span>{selectedCount} selected</span>
    <button type="button" className="kg-panel-close" onClick={onClose}>Close</button>
    <small>{statusText}</small>
  </div>
);

const GraphInspector: React.FC<{ item: DetailItem | null; selectedNodes: string[] }> = ({ item, selectedNodes }) => (
  <div className="kg-panel-body">
    <section className="kg-section">
      <h3>Inspector</h3>
      {item ? (
        <dl className="kg-inspector">
          <dt>Type</dt>
          <dd>{item.type}</dd>
          <dt>Name</dt>
          <dd>{'name' in item.data ? item.data.name : item.data.type}</dd>
          <dt>ID</dt>
          <dd>{item.data.id}</dd>
          <dt>Description</dt>
          <dd>{item.data.description || 'No description yet.'}</dd>
        </dl>
      ) : (
        <p>Tap nodes to add or remove them from the current selection. Select multiple nodes to build workflows or ask for edge proposals.</p>
      )}
    </section>
    <section className="kg-section">
      <h3>Create from scratch</h3>
      <p>Seed the KG with a domain, source text/files, schema strictness, and an initial AI proposal. This first slice keeps the proposal boundary ready.</p>
      <div className="kg-mini-grid">
        <span>Domain seed</span>
        <span>Schema draft</span>
        <span>Source import</span>
        <span>Approval diff</span>
      </div>
      <p className="kg-muted">{selectedNodes.length} nodes currently selected for contextual actions.</p>
    </section>
  </div>
);

const QueryWorkspace: React.FC<{
  query: string;
  result: RagResult | null;
  onQueryChange: (query: string) => void;
  onRun: () => void;
}> = ({ query, result, onQueryChange, onRun }) => (
  <div className="kg-task-page">
    <section className="kg-task-card kg-task-card--primary">
      <div className="kg-card-header">
        <div>
          <p className="kg-kicker">RAG query</p>
          <h2>Graph-grounded retrieval</h2>
        </div>
        <span>{result ? `${result.coverage.matched_nodes} nodes` : 'ready'}</span>
      </div>
      <div className="kg-search-row">
        <input value={query} onChange={(event) => onQueryChange(event.target.value)} placeholder="Ask about the active graph" />
        <button type="button" className="kg-primary" onClick={onRun}>Run</button>
      </div>
      {result && (
        <>
          <div className="kg-metrics">
            <span>{result.coverage.embedding_backend}</span>
            <span>{result.coverage.embedding_dimensions ?? '?'} dims</span>
            <span>{result.coverage.expanded_neighbors ?? 0} neighbors</span>
            <span>{result.coverage.matched_sources ?? 0} sources</span>
          </div>
          <p>{result.answer}</p>
        </>
      )}
    </section>
    <section className="kg-task-card">
      <div className="kg-card-header">
        <h3>Citations</h3>
        <span>{result?.citations.length ?? 0}</span>
      </div>
      <div className="rag-trace-list">
        {(result?.citations ?? []).map((citation) => (
          <article key={`${citation.kind}-${citation.id}`}>
            <strong>{citation.title}</strong>
            <p>{citation.snippet || citation.id}</p>
            <small>{citation.kind} - score {citation.score?.toFixed(2) ?? '?'}</small>
          </article>
        ))}
      </div>
    </section>
  </div>
);

const ReviewWorkspace: React.FC<{
  proposals: AiProposal[];
  gapReport: GapReport | null;
  onReview: (proposalId: string, decision: 'approve' | 'reject') => void;
  onRefresh: () => void;
  onRunGaps: () => void;
}> = ({ proposals, gapReport, onReview, onRefresh, onRunGaps }) => (
  <div className="kg-task-page kg-task-page--review">
    <section className="kg-task-card">
      <div className="kg-card-header">
        <div>
          <p className="kg-kicker">Proposal queue</p>
          <h2>Review changes</h2>
        </div>
        <button type="button" onClick={onRefresh}>Refresh</button>
      </div>
      {proposals.length === 0 && <p className="kg-muted">No proposals are waiting for review.</p>}
      {proposals.slice(0, 8).map((proposal) => (
        <article className="kg-list-item" key={proposal.id}>
          <div className="kg-row">
            <strong>{proposal.title}</strong>
            <span>{proposal.status}</span>
          </div>
          <p>{proposal.intent}</p>
          <small>{proposal.patches.length} patch(es), {proposal.affected_nodes.length} affected node(s)</small>
          {proposal.status === 'pending' && (
            <div className="kg-actions">
              <button type="button" onClick={() => onReview(proposal.id, 'approve')}>Approve</button>
              <button type="button" onClick={() => onReview(proposal.id, 'reject')}>Reject</button>
            </div>
          )}
        </article>
      ))}
    </section>
    <section className="kg-task-card">
      <div className="kg-card-header">
        <div>
          <p className="kg-kicker">Quality</p>
          <h2>Gaps summary</h2>
        </div>
        <button type="button" onClick={onRunGaps}>Analyze</button>
      </div>
      <div className="kg-metrics">
        <span>{gapReport?.summary.nodes ?? 0} nodes</span>
        <span>{gapReport?.summary.edges ?? 0} edges</span>
        <span>{gapReport?.summary.gaps ?? 0} gaps</span>
        <span>{gapReport ? 'fresh' : 'not run'}</span>
      </div>
      {(gapReport?.gaps ?? []).slice(0, 4).map((gap) => (
        <article className="kg-list-item" key={gap.id}>
          <strong>{gap.title}</strong>
          <p>{gap.description}</p>
        </article>
      ))}
    </section>
  </div>
);

const MoreWorkspace: React.FC<{
  databases: KgDatabasesResponse | null;
  runtime: RagRuntimeStatus | null;
  activeProject: RagProject | null;
  onRuntimeAction: (profileId: string, action: 'start' | 'stop') => void;
  onOpenGaps: () => void;
  onOpenExplore: () => void;
}> = ({ databases, runtime, activeProject, onRuntimeAction, onOpenGaps, onOpenExplore }) => (
  <div className="kg-task-page">
    <section className="kg-task-card">
      <div className="kg-card-header">
        <div>
          <p className="kg-kicker">More</p>
          <h2>Workspace controls</h2>
        </div>
        <span>{activeProject?.kind ?? 'no project'}</span>
      </div>
      <div className="kg-mini-grid">
        <button type="button" onClick={onOpenGaps}>Graph gaps</button>
        <button type="button" onClick={onOpenExplore}>3D preview</button>
        <span>Workflow templates</span>
        <span>Settings shell</span>
      </div>
    </section>
    <section className="kg-task-card">
      <div className="kg-card-header">
        <h3>Runtime</h3>
        <span>{runtime?.profiles.filter((profile) => profile.running).length ?? 0} running</span>
      </div>
      <div className="rag-runtime-list">
        {(runtime?.profiles ?? []).map((profile) => (
          <article key={profile.id}>
            <div>
              <strong>{profile.name}</strong>
              <small>{profile.url} - {profile.pooling}</small>
            </div>
            <div className="kg-actions">
              <button type="button" onClick={() => onRuntimeAction(profile.id, 'start')} disabled={profile.running || !profile.model_available}>Start</button>
              <button type="button" onClick={() => onRuntimeAction(profile.id, 'stop')} disabled={!profile.running}>Stop</button>
            </div>
          </article>
        ))}
      </div>
    </section>
    <section className="kg-task-card">
      <div className="kg-card-header">
        <h3>KG databases</h3>
        <span>{databases?.databases.length ?? 0}</span>
      </div>
      <div className="rag-load-list">
        {(databases?.databases ?? []).slice(0, 8).map((item) => (
          <article key={item.id}>
            <strong>{item.name}</strong>
            <p>{item.description}</p>
            <small>{item.available ? item.resolved_path : 'missing'} - {item.stats?.nodes ?? 0} nodes</small>
          </article>
        ))}
      </div>
    </section>
  </div>
);

const RagStudio: React.FC<{
  projects: RagProjectsResponse | null;
  activeProject: RagProject | null;
  databases: KgDatabasesResponse | null;
  providers: RagProviderStatus | null;
  generationProviders: RagGenerationProviderStatus | null;
  runtime: RagRuntimeStatus | null;
  runtimeLogs: Record<string, string[]>;
  sources: RagSource[];
  runs: RagPipelineRun[];
  pipelineLogs: Record<string, string[]>;
  nlPreview: RagNlCommandPreview | null;
  query: string;
  provider: string;
  extractionProvider: string;
  sourceTitle: string;
  sourceContent: string;
  sourcePath: string;
  sourceMode: 'text' | 'path';
  chunkSize: number;
  chunkOverlap: number;
  nlIntent: string;
  result: RagResult | null;
  onQueryChange: (query: string) => void;
  onProviderChange: (provider: string) => void;
  onExtractionProviderChange: (provider: string) => void;
  onSourceTitleChange: (title: string) => void;
  onSourceContentChange: (content: string) => void;
  onSourcePathChange: (path: string) => void;
  onSourceModeChange: (mode: 'text' | 'path') => void;
  onChunkSizeChange: (value: number) => void;
  onChunkOverlapChange: (value: number) => void;
  onNlIntentChange: (intent: string) => void;
  onRunQuery: () => void;
  onCreateProject: (template: RagTemplate) => void;
  onLoadProject: (project: RagProject) => void;
  onAddSource: () => void;
  onStartPipeline: (configOverride?: Record<string, unknown>) => void;
  onCancelPipeline: (runId: string) => void;
  onPreviewIntent: () => void;
  onImportCookbook: () => void;
  onRefresh: () => void;
  onRuntimeAction: (profileId: string, action: 'start' | 'stop') => void;
}> = ({
  projects,
  activeProject,
  databases,
  providers,
  generationProviders,
  runtime,
  runtimeLogs,
  sources,
  runs,
  pipelineLogs,
  nlPreview,
  query,
  provider,
  extractionProvider,
  sourceTitle,
  sourceContent,
  sourcePath,
  sourceMode,
  chunkSize,
  chunkOverlap,
  nlIntent,
  result,
  onQueryChange,
  onProviderChange,
  onExtractionProviderChange,
  onSourceTitleChange,
  onSourceContentChange,
  onSourcePathChange,
  onSourceModeChange,
  onChunkSizeChange,
  onChunkOverlapChange,
  onNlIntentChange,
  onRunQuery,
  onCreateProject,
  onLoadProject,
  onAddSource,
  onStartPipeline,
  onCancelPipeline,
  onPreviewIntent,
  onImportCookbook,
  onRefresh,
  onRuntimeAction,
}) => {
  const providerItems: RagProviderItem[] = providers ? Object.values(providers.providers) as RagProviderItem[] : [];
  const generationItems = generationProviders
    ? Object.values(generationProviders.providers) as RagGenerationProviderStatus['providers'][string][]
    : [];
  const runtimeProfiles = runtime?.profiles ?? [];
  const latestRun = runs[0];
  const stages = [
    { id: 'project', label: 'Project', status: activeProject ? 'ready' : 'empty', detail: activeProject?.kind ?? 'choose project' },
    { id: 'sources', label: 'Sources', status: 'draft', detail: 'inspect only' },
    { id: 'configure', label: 'Configure', status: providers?.selected ? 'ready' : 'draft', detail: provider },
    { id: 'run', label: 'Run', status: latestRun?.status ?? 'empty', detail: latestRun ? `${latestRun.progress}%` : 'idle' },
    { id: 'proposal', label: 'Proposal', status: latestRun?.proposal_id ? 'ready' : 'draft', detail: latestRun?.proposal_id ?? 'review queue' },
    { id: 'query', label: 'Query', status: result ? 'ready' : 'draft', detail: 'retrieval test' },
    { id: 'graph-ready', label: 'Graph Ready', status: activeProject?.database_id ? 'ready' : 'draft', detail: `${activeProject?.counts?.nodes ?? 0} nodes` },
  ];

  return (
    <div className="rag-studio">
      <section className="rag-project-bar">
        <div>
          <p className="kg-kicker">Active RAG project</p>
          <h2>{activeProject?.name ?? 'No project loaded'}</h2>
          <small>{activeProject?.description ?? 'Create or load a bundle/KG to begin.'}</small>
        </div>
        <div className="rag-project-actions">
          <button type="button" onClick={onRefresh}>Refresh</button>
          <span>{providers?.selected ?? 'onnx_minilm'}</span>
        </div>
      </section>

      <section className="rag-stage-strip" aria-label="RAG pipeline stages">
        {stages.map((stage, index) => (
          <article className={`rag-stage-card rag-stage-card--${stage.status}`} key={stage.id}>
            <span>{index + 1}</span>
            <strong>{stage.label}</strong>
            <p>{stage.detail}</p>
          </article>
        ))}
      </section>

      <section className="rag-workbench-grid" aria-label="RAG pipeline cards">
        <div className="rag-workbench-panel rag-pipeline-card">
          <div className="kg-row">
            <h3>Project</h3>
            <small>Create or load</small>
          </div>
          <div className="rag-template-list">
            {(projects?.templates ?? []).map((template) => (
              <button type="button" key={template.id} onClick={() => onCreateProject(template)}>
                <strong>{template.name}</strong>
                <small>{template.description}</small>
              </button>
            ))}
          </div>
          <details className="kg-advanced">
            <summary>Load existing</summary>
          <div className="rag-load-list">
            {(projects?.projects ?? []).slice(0, 8).map((project) => (
              <button
                type="button"
                key={project.id}
                className={activeProject?.id === project.id ? 'active' : ''}
                onClick={() => onLoadProject(project)}
              >
                <strong>{project.name}</strong>
                <span>{project.kind}</span>
                <small>
                  {project.counts?.nodes ?? 0} nodes - {project.counts?.edges ?? 0} edges - {project.available === false ? 'missing' : 'available'}
                </small>
              </button>
            ))}
          </div>
          </details>
          <button type="button" className="kg-primary" onClick={onImportCookbook}>Import Cookbook</button>
        </div>

        <div className="rag-workbench-panel rag-pipeline-card">
          <div className="kg-row">
            <h3>Sources</h3>
            <small>{sources.length} imported</small>
          </div>
          <div className="kg-segmented">
            <button type="button" className={sourceMode === 'text' ? 'active' : ''} onClick={() => onSourceModeChange('text')}>Text</button>
            <button type="button" className={sourceMode === 'path' ? 'active' : ''} onClick={() => onSourceModeChange('path')}>Path</button>
          </div>
          <input value={sourceTitle} onChange={(event) => onSourceTitleChange(event.target.value)} placeholder="Source title" />
          {sourceMode === 'text' ? (
            <textarea value={sourceContent} onChange={(event) => onSourceContentChange(event.target.value)} placeholder="Paste source material for the NLKE run" />
          ) : (
            <input value={sourcePath} onChange={(event) => onSourcePathChange(event.target.value)} placeholder="~/path/to/file-or-folder" />
          )}
          <button type="button" onClick={onAddSource} disabled={!activeProject || activeProject.kind !== 'bundle'}>
            Add Source
          </button>
          <div className="rag-trace-list">
            {sources.slice(0, 4).map((source) => (
              <article key={source.id}>
                <strong>{source.title}</strong>
                <small>{source.source_type} - {source.content_hash.slice(0, 10)}</small>
              </article>
            ))}
          </div>
        </div>

        <div className="rag-workbench-panel rag-pipeline-card">
          <div className="kg-row">
            <h3>Configure</h3>
            <small>preview before run</small>
          </div>
          <div className="kg-search-row">
            <input value={nlIntent} onChange={(event) => onNlIntentChange(event.target.value)} />
            <button type="button" onClick={onPreviewIntent} disabled={!activeProject || activeProject.kind !== 'bundle'}>Preview</button>
          </div>
          {nlPreview && (
            <div className="kg-metrics">
              <span>{String(nlPreview.config.embedding_provider ?? provider)}</span>
              <span>{String(nlPreview.config.extraction_provider ?? extractionProvider)}</span>
              <span>{String(nlPreview.config.chunk_size ?? chunkSize)} chars</span>
            </div>
          )}
          <details className="kg-advanced">
            <summary>Advanced providers and chunking</summary>
            <div className="kg-row">
              <h4>Embedders</h4>
              <small>{providers?.fallback_order.join(' -> ')}</small>
            </div>
            <div className="rag-provider-grid">
              {providerItems.map((item) => (
                <button
                  type="button"
                  key={item.id}
                  className={provider === item.id ? 'active' : ''}
                  onClick={() => onProviderChange(item.id)}
                >
                  <strong>{item.id}</strong>
                  <small>{item.available ? 'available' : 'unavailable'} - {item.dimensions ?? '?'} dims</small>
                  {item.url_env && <small>{item.url_configured ? item.url_env : `needs ${item.url_env}`}</small>}
                </button>
              ))}
            </div>
            <div className="kg-row">
              <h4>Extraction</h4>
              <small>{generationProviders?.selected ?? 'gemini'}</small>
            </div>
            <div className="rag-provider-grid">
              {generationItems.map((item) => (
                <button
                  type="button"
                  key={item.id}
                  className={extractionProvider === item.id ? 'active' : ''}
                  onClick={() => onExtractionProviderChange(item.id)}
                >
                  <strong>{item.id}</strong>
                  <small>{item.available ? 'available' : 'fallback only'} - {item.model}</small>
                </button>
              ))}
            </div>
            <label>
              Chunk size
              <input type="number" min={300} max={6000} value={chunkSize} onChange={(event) => onChunkSizeChange(Number(event.target.value))} />
            </label>
            <label>
              Overlap
              <input type="number" min={0} max={1000} value={chunkOverlap} onChange={(event) => onChunkOverlapChange(Number(event.target.value))} />
            </label>
          </details>
        </div>

        <div className="rag-workbench-panel rag-pipeline-card">
          <div className="kg-row">
            <h3>Run</h3>
            <small>{latestRun ? `${latestRun.stage} - ${latestRun.status}` : 'idle'}</small>
          </div>
          <div className="kg-actions">
            <button type="button" className="kg-primary" onClick={() => onStartPipeline()} disabled={!activeProject || activeProject.kind !== 'bundle' || sources.length === 0}>
              Run NLKE
            </button>
            {latestRun && (latestRun.status === 'queued' || latestRun.status === 'running') && (
              <button type="button" onClick={() => onCancelPipeline(latestRun.id)}>Cancel</button>
            )}
          </div>
          {latestRun && (
            <>
              <div className="rag-progress">
                <span style={{ width: `${latestRun.progress}%` }} />
              </div>
              <div className="kg-metrics">
                <span>{latestRun.progress}%</span>
                <span>{latestRun.summary?.patches ? `${latestRun.summary.patches} patches` : latestRun.status}</span>
                <span>{latestRun.proposal_id ?? 'proposal pending'}</span>
              </div>
              {latestRun.error && <p className="kg-error">{latestRun.error}</p>}
              <details className="kg-advanced">
                <summary>Run logs</summary>
                {pipelineLogs[latestRun.id]?.length > 0 && (
                  <pre>{pipelineLogs[latestRun.id].slice(-8).join('\n')}</pre>
                )}
              </details>
            </>
          )}
        </div>

        <div className="rag-workbench-panel rag-pipeline-card">
          <div className="kg-row">
            <h3>Proposal</h3>
            <small>{latestRun?.proposal_id ?? 'review then apply'}</small>
          </div>
          <p>Pipeline output lands in the proposal queue before graph mutation. Review remains the approval boundary for KG writes.</p>
        </div>

        <div className="rag-workbench-panel rag-pipeline-card">
          <div className="kg-row">
            <h3>Runtime</h3>
            <small>{runtime?.llama_server_available ? 'llama-server ready' : 'llama-server missing'}</small>
          </div>
          <details className="kg-advanced">
            <summary>Runtime controls</summary>
          <div className="rag-runtime-list">
            {runtimeProfiles.map((profile) => (
              <article key={profile.id}>
                <div>
                  <strong>{profile.name}</strong>
                  <small>{profile.url} - {profile.pooling}</small>
                </div>
                <div className="kg-actions">
                  <button type="button" onClick={() => onRuntimeAction(profile.id, 'start')} disabled={profile.running || !profile.model_available}>
                    Start
                  </button>
                  <button type="button" onClick={() => onRuntimeAction(profile.id, 'stop')} disabled={!profile.running}>
                    Stop
                  </button>
                </div>
                <small>{profile.running ? `running pid ${profile.pid}` : profile.start_command}</small>
                {runtimeLogs[profile.id]?.length > 0 && (
                  <pre>{runtimeLogs[profile.id].slice(-4).join('\n')}</pre>
                )}
              </article>
            ))}
          </div>
          </details>
        </div>

        <div className="rag-workbench-panel rag-pipeline-card">
          <div className="kg-row">
            <h3>Query</h3>
            <small>{provider}</small>
          </div>
          <div className="kg-search-row">
            <input value={query} onChange={(event) => onQueryChange(event.target.value)} />
            <button type="button" onClick={onRunQuery}>Run</button>
          </div>
          {result && (
            <>
              <div className="kg-metrics">
                <span>{result.coverage.embedding_backend}</span>
                <span>{result.coverage.embedding_dimensions ?? '?'} dims</span>
                <span>{result.coverage.expanded_neighbors ?? 0} neighbors</span>
              </div>
              <p>{result.answer}</p>
              <div className="rag-trace-list">
                {result.citations.map((citation) => (
                  <article key={`${citation.kind}-${citation.id}`}>
                    <strong>{citation.title}</strong>
                    <p>{citation.snippet || citation.id}</p>
                    <small>{citation.kind} - score {citation.score?.toFixed(2) ?? '?'}</small>
                  </article>
                ))}
              </div>
            </>
          )}
        </div>

        <div className="rag-workbench-panel rag-pipeline-card">
          <div className="kg-row">
            <h3>Graph Ready</h3>
            <small>{databases?.databases.length ?? 0} entries</small>
          </div>
          <p>Graph upgrade hooks are reserved here: shared inspector, graph task destination, and database activation stay in place for the next cycle.</p>
          <div className="rag-load-list">
            {(databases?.databases ?? []).slice(0, 6).map((item) => (
              <article key={item.id}>
                <strong>{item.name}</strong>
                <p>{item.description}</p>
                <small>{item.available ? item.resolved_path : 'missing'} - {item.stats?.nodes ?? 0} nodes</small>
              </article>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
};

const RagStudioDrawer: React.FC<{
  providers: RagProviderStatus | null;
  runtime: RagRuntimeStatus | null;
  activeProject: RagProject | null;
}> = ({ providers, runtime, activeProject }) => (
  <div className="kg-panel-body">
    <section className="kg-section">
      <h3>Studio state</h3>
      <dl className="kg-inspector">
        <dt>Project</dt>
        <dd>{activeProject?.name ?? 'None'}</dd>
        <dt>Kind</dt>
        <dd>{activeProject?.kind ?? 'n/a'}</dd>
        <dt>Embedder</dt>
        <dd>{providers?.selected ?? 'onnx_minilm'}</dd>
        <dt>Runtime</dt>
        <dd>{runtime?.profiles.filter((profile) => profile.running).length ?? 0} running</dd>
      </dl>
    </section>
    <section className="kg-section">
      <h3>Next cycle</h3>
      <p>Runnable pipeline actions will wire source import, chunking, batch embedding, graph construction, and eval result storage.</p>
    </section>
  </div>
);

const Explore3DPreview: React.FC<{ selectedCount: number }> = ({ selectedCount }) => (
  <div className="kg-3d">
    {Array.from({ length: 42 }).map((_, index) => (
      <span
        key={index}
        style={{
          left: `${8 + ((index * 17) % 84)}%`,
          top: `${10 + ((index * 29) % 76)}%`,
          transform: `translateZ(${(index % 7) * 12}px) scale(${0.72 + (index % 5) * 0.1})`,
        }}
      />
    ))}
    <div>
      <p>Read-only 3D exploration</p>
      <h2>Cluster Map</h2>
      <small>{selectedCount} selected nodes will be highlighted when the Three.js view is wired.</small>
    </div>
  </div>
);

const ExplorePanel: React.FC = () => (
  <div className="kg-panel-body">
    <section className="kg-section">
      <h3>3D purpose</h3>
      <p>V1 keeps 3D read-only: cluster navigation, path tracing, community coloring, and quick return to 2D for edits.</p>
    </section>
  </div>
);

const GapsPanel: React.FC<{ report: GapReport | null; onRun: () => void }> = ({ report, onRun }) => (
  <div className="kg-panel-body">
    <button type="button" className="kg-primary" onClick={onRun}>Run gap analysis</button>
    {report && (
      <>
        <div className="kg-metrics">
          <span>{report.summary.nodes} nodes</span>
          <span>{report.summary.edges} edges</span>
          <span>{report.summary.gaps} gaps</span>
        </div>
        {report.gaps.map((gap) => (
          <article className="kg-list-item" key={gap.id}>
            <strong>{gap.title}</strong>
            <p>{gap.description}</p>
            <small>{gap.recommendation}</small>
          </article>
        ))}
      </>
    )}
  </div>
);

const RagPanel: React.FC<{
  query: string;
  result: RagResult | null;
  onQueryChange: (query: string) => void;
  onRun: () => void;
}> = ({ query, result, onQueryChange, onRun }) => (
  <div className="kg-panel-body">
    <div className="kg-search-row">
      <input value={query} onChange={(event) => onQueryChange(event.target.value)} />
      <button type="button" onClick={onRun}>Query</button>
    </div>
    {result && (
      <section className="kg-section">
        <h3>Answer scaffold</h3>
        <p>{result.answer}</p>
        <div className="kg-metrics">
          <span>{result.coverage.matched_nodes} nodes</span>
          <span>{result.coverage.matched_sources ?? 0} sources</span>
          <span>{result.coverage.expanded_neighbors ?? 0} neighbors</span>
          <span>{result.coverage.embedding_backend}</span>
        </div>
        {result.citations.map((citation) => (
          <article className="kg-list-item" key={citation.id}>
            <strong>{citation.title}</strong>
            <p>{citation.snippet || citation.id}</p>
            {citation.score !== undefined && (
              <small>
                score {citation.score.toFixed(2)}
                {citation.expanded_from ? ` via ${citation.via_edge || citation.expanded_from}` : ''}
              </small>
            )}
          </article>
        ))}
      </section>
    )}
  </div>
);

const WorkflowPanel: React.FC = () => (
  <div className="kg-panel-body">
    <section className="kg-section">
      <h3>Template-driven KG work</h3>
      <p>MemoryLog patterns are now part of the plan: reusable templates, session state, context injection, and three TODO levels.</p>
      <div className="kg-mini-grid">
        <span>L1 current</span>
        <span>L2 discovered</span>
        <span>L3 strategic</span>
        <span>Context pack</span>
      </div>
    </section>
  </div>
);

const AiPanel: React.FC<{
  proposals: AiProposal[];
  onReview: (proposalId: string, decision: 'approve' | 'reject') => void;
  onRefresh: () => void;
}> = ({ proposals, onReview, onRefresh }) => (
  <div className="kg-panel-body">
    <button type="button" className="kg-primary" onClick={onRefresh}>Refresh proposals</button>
    {proposals.length === 0 && <p>No proposals yet. Create one from chat edge suggestions or the backend API.</p>}
    {proposals.map((proposal) => (
      <article className="kg-list-item" key={proposal.id}>
        <div className="kg-row">
          <strong>{proposal.title}</strong>
          <span>{proposal.status}</span>
        </div>
        <p>{proposal.intent}</p>
        <small>{proposal.patches.length} patch(es), {proposal.affected_nodes.length} affected node(s)</small>
        {proposal.validation && !proposal.validation.valid && (
          <p className="kg-error">{proposal.validation.errors.join(', ')}</p>
        )}
        {proposal.status === 'pending' && (
          <div className="kg-actions">
            <button type="button" onClick={() => onReview(proposal.id, 'approve')}>Approve</button>
            <button type="button" onClick={() => onReview(proposal.id, 'reject')}>Reject</button>
          </div>
        )}
      </article>
    ))}
  </div>
);

export default Layout;
