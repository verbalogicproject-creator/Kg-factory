import React, { useState, useEffect } from 'react';
import { listStudios } from './api/studios';
import { listCatalog, issueOperation } from './api/sag';
import { getBaseUrl, setBaseUrl } from './api/client';
import type { StudioInfo } from './types/nof';
import type { SAGCatalogEntry } from './types/sag';
import { useSAGEvents } from './hooks/useSAGEvents';
import { useSessionReplay } from './hooks/useSessionReplay';
import { useUIDirectives } from './hooks/useUIDirectives';

// Components
import { TransportBar } from './components/TransportBar';
import { SessionPane } from './components/SessionPane';
import { ChatPanel } from './components/ChatPanel';
import { ContextTracksPanel } from './components/chat/ContextTracksPanel';
import { EventStreamView } from './components/EventStreamView';
import { PatchBayView } from './components/PatchBayView';
import { BrowserPane } from './components/BrowserPane';
import { StudioPane } from './components/StudioPane';
import { AtlasConsole } from './components/AtlasConsole';
import { NarrationBanner } from './components/NarrationBanner';
import { installAtlasErrorCapture } from './lib/atlas-console';
import { installAriaCoreSmoke } from './lib/aria-core-bootstrap';

// Icons
import {
  Layers,
  Activity,
  Network,
  BookOpen,
  Sliders,
  Settings,
  AlertTriangle,
  Grid,
  MessageSquare
} from 'lucide-react';

export default function App() {
  // 1. Session Setup
  const [sessionId, setSessionId] = useState<string>(() => {
    const params = new URLSearchParams(window.location.search);
    const urlSession = params.get('session_id');
    if (urlSession) return urlSession;
    const localSession = localStorage.getItem('hub_last_session_id');
    if (localSession) return localSession;
    const freshSession = 'session_' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('hub_last_session_id', freshSession);
    return freshSession;
  });

  // URL sync
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get('session_id') !== sessionId) {
      params.set('session_id', sessionId);
      window.history.replaceState({}, '', `${window.location.pathname}?${params.toString()}`);
      localStorage.setItem('hub_last_session_id', sessionId);
    }
  }, [sessionId]);

  // Install Atlas global error capture once per session
  useEffect(() => {
    installAtlasErrorCapture(sessionId);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // intentionally run once on mount

  // Stage 1 — register aria-core with SAG and expose window.__ariaCore for
  // CHECKPOINT-B smoke testing. Idempotent; the Promise is cached inside
  // installAriaCoreSmoke so React StrictMode's double-mount is safe.
  useEffect(() => {
    installAriaCoreSmoke(sessionId).catch((err) => {
      // Bootstrap failure is non-fatal — Hub continues without aria-core.
      // eslint-disable-next-line no-console
      console.warn('[aria-core] bootstrap failed:', err);
    });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // intentionally run once on mount

  // Mobile viewport detection
  const [isMobile, setIsMobile] = useState(() => {
    if (typeof window !== 'undefined') {
      return window.innerWidth <= 768;
    }
    return false;
  });
  const [showMobileDrawer, setShowMobileDrawer] = useState(false);
  const [showMobileChat, setShowMobileChat] = useState(false);

  useEffect(() => {
    const handleResize = () => {
      const mobile = window.innerWidth <= 768;
      setIsMobile(mobile);
      if (!mobile) {
        setShowMobileDrawer(false);
        setShowMobileChat(false);
      }
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  // 2. Client config state (modal settings)
  const [showConfig, setShowConfig] = useState(false);
  const [configUrl, setConfigUrl] = useState(getBaseUrl());

  // 3. Application Data States
  const [studios, setStudios] = useState<StudioInfo[]>([]);
  const [catalog, setCatalog] = useState<SAGCatalogEntry[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'canvas' | 'mixer' | 'patchbay' | 'browser'>('canvas');
  const [chatInput, setChatInput] = useState('');

  // Hooks
  const { events, allEvents, isConnected, error: eventsError, refetch } = useSAGEvents(sessionId);
  // Cycle 5.5 — SAG-driven dogfood. allEvents (not session-filtered) feeds
  // the directive listener; UI directives are session-agnostic by design.
  useUIDirectives(allEvents);
  const {
    replayState,
    isLiveMode,
    playheadIndex,
    setPlayheadIndex,
    playbackSpeed,
    setPlaybackSpeed,
    isPlaying,
    setIsPlaying,
    jumpToLive,
  } = useSessionReplay(events);

  // Derive last chat message for mobile preview
  const lastChatMessage = [...events]
    .reverse()
    .find((ev) => ['meta.user_message', 'meta.assistant_message'].includes(ev.kind));

  // Discover studios and catalog on load
  const loadDiscoveryData = async () => {
    try {
      const studioRes = await listStudios();
      setStudios(studioRes.studios || []);
    } catch (err) {
      console.warn('Failed to list studios:', err);
    }

    setCatalogLoading(true);
    try {
      const catalogRes = await listCatalog();
      setCatalog(catalogRes.catalog || []);
    } catch (err) {
      console.warn('Failed to fetch SAG catalog:', err);
    } finally {
      setCatalogLoading(false);
    }
  };

  useEffect(() => {
    loadDiscoveryData();
  }, [configUrl]); // Reload if API configs change

  // Handle studio load/unload operation calls
  const handleToggleStudio = async (studioId: string) => {
    const isLoaded = replayState.loadedStudios.includes(studioId);
    const kind = isLoaded ? 'sag.studio_unloaded' : 'sag.studio_loaded';
    const input = isLoaded ? 'unload_studio' : 'load_studio';

    try {
      await issueOperation({
        target: { system: 'sag', kind },
        input,
        payload: { studio_id: studioId },
        session_id: sessionId,
      });
      refetch();
    } catch (err: any) {
      alert(`Failed to load/unload studio: ${err.message}`);
    }
  };

  // Handle user chat message operation
  const handleSendMessage = async (text: string, resolvedReferent: any | null) => {
    await issueOperation({
      target: { system: 'sag', kind: 'meta.user_message' },
      input: 'send_message',
      payload: {
        text,
        resolved_referent: resolvedReferent,
      },
      session_id: sessionId,
    });
    refetch();
  };

  const handleConfigSave = (e: React.FormEvent) => {
    e.preventDefault();
    setBaseUrl(configUrl);
    setShowConfig(false);
    // Reload window to re-initialize WS and http hooks cleanly
    window.location.reload();
  };

  const handleFirstRunAction = (action: 'load' | 'chat' | 'catalog') => {
    if (action === 'load') {
      if (isMobile) {
        setShowMobileDrawer(true);
      } else {
        const listEl = document.querySelector('.studio-list');
        if (listEl) {
          listEl.scrollIntoView({ behavior: 'smooth' });
        }
      }
    } else if (action === 'chat') {
      if (isMobile) {
        setShowMobileChat(true);
      }
      setTimeout(() => {
        document.querySelector<HTMLInputElement>('.chat-text-input')?.focus();
      }, 100);
    } else if (action === 'catalog') {
      setActiveTab('browser');
    }
  };

  return (
    <div className="app-container">
      {/* Cycle 5.5 — SAG-driven narration banner. Fixed-top, fires on
          meta.ui_directive events with action='narrate'. Used by the
          SAG dogfood demo at scripts/sag-dogfood-demo.py. */}
      <NarrationBanner />
      {/* 1. Header */}
      <header className="app-header">
        <div className="app-logo">
          <Sliders className="logo-icon" size={20} />
          <h1>KG-FACTORY // HUB</h1>
        </div>

        <div className="header-controls">
          <button
            className="key-config-btn"
            onClick={() => setShowConfig(true)}
            title="Configure connection settings"
          >
            <Settings size={16} />
          </button>
        </div>
      </header>

      {/* 2. Navigation Tab Row */}
      <nav className="nav-tabs">
        <button
          className={`nav-tab ${activeTab === 'canvas' ? 'active' : ''}`}
          onClick={() => setActiveTab('canvas')}
        >
          <Grid size={14} /> Rack Canvas
        </button>
        <button
          className={`nav-tab ${activeTab === 'mixer' ? 'active' : ''}`}
          onClick={() => setActiveTab('mixer')}
        >
          <Activity size={14} /> Event Mixer
        </button>
        <button
          className={`nav-tab ${activeTab === 'patchbay' ? 'active' : ''}`}
          onClick={() => setActiveTab('patchbay')}
        >
          <Network size={14} /> Patch Bay
        </button>
        <button
          className={`nav-tab ${activeTab === 'browser' ? 'active' : ''}`}
          onClick={() => setActiveTab('browser')}
        >
          <BookOpen size={14} /> Event Browser
        </button>
      </nav>

      {/* 3. Main Workspace Area */}
      <div className="workspace-layout">
        <div className="main-content-pane">
          {eventsError && (
            <div className="system-notice error" style={{ margin: '12px' }}>
              <AlertTriangle size={12} className="inline-icon" />
              <span>
                Backend connection error: {eventsError}. Please verify the server is running and
                your VITE_AGENT_KEY is configured in the .env file.
              </span>
            </div>
          )}

          <div className="pane-view-container">
            {activeTab === 'canvas' && (
              <div className="studios-canvas-grid">
                {events.length === 0 ? (
                  <div className="first-run-hint-card">
                    <h2>Let's get started.</h2>
                    <div className="first-run-actions">
                      <button type="button" className="first-run-action-btn" onClick={() => handleFirstRunAction('load')}>
                        <Layers size={16} />
                        <span>Load a studio</span>
                      </button>
                      <button type="button" className="first-run-action-btn" onClick={() => handleFirstRunAction('chat')}>
                        <MessageSquare size={16} />
                        <span>Send a chat message</span>
                      </button>
                      <button type="button" className="first-run-action-btn" onClick={() => handleFirstRunAction('catalog')}>
                        <BookOpen size={16} />
                        <span>Inspect the event catalog</span>
                      </button>
                    </div>
                    <p className="first-run-footer">
                      Everything you do is recorded as a SAG event. Try one to see it appear in the Event Mixer.
                    </p>
                  </div>
                ) : replayState.loadedStudios.length > 0 ? (
                  replayState.loadedStudios.map((studioId) => (
                    <div key={studioId} className="studio-pane-card">
                      <div className="studio-pane-header">
                        <span className="studio-pane-title">{studioId.toUpperCase()}</span>
                        <div className="studio-pane-actions">
                          <button
                            className="studio-pane-close"
                            onClick={() => handleToggleStudio(studioId)}
                            title="Unload studio"
                          >
                            &times;
                          </button>
                        </div>
                      </div>
                      <StudioPane
                        studioId={studioId}
                        sessionId={sessionId}
                        onOperationSuccess={refetch}
                      />
                    </div>
                  ))
                ) : (
                  <div className="no-selection-state">
                    <Layers size={32} />
                    <p>No active studio canvases loaded in this session.</p>
                    <button type="button" className="sandbox-submit-btn" style={{ width: 'auto', marginTop: '12px' }} onClick={() => handleFirstRunAction('load')}>
                      Load a Studio
                    </button>
                  </div>
                )}
              </div>
            )}

            {activeTab === 'mixer' && (
              <EventStreamView
                events={events}
                onSendTestEvent={() => {
                  setChatInput('hello');
                  if (isMobile) {
                    setShowMobileChat(true);
                  }
                  setTimeout(() => {
                    document.querySelector<HTMLInputElement>('.chat-text-input')?.focus();
                  }, 100);
                }}
              />
            )}

            {activeTab === 'patchbay' && (
              replayState.loadedStudios.length > 0 ? (
                <PatchBayView loadedStudios={replayState.loadedStudios} events={events} />
              ) : (
                <div className="patch-bay-empty">
                  <Network size={32} />
                  <p>No studios loaded. Load studios to see wiring.</p>
                  <button type="button" className="sandbox-submit-btn" style={{ width: 'auto', marginTop: '12px' }} onClick={() => handleFirstRunAction('load')}>
                    Load Studios First
                  </button>
                </div>
              )
            )}

            {activeTab === 'browser' && <BrowserPane catalog={catalog} loading={catalogLoading} />}
          </div>

          {/* Persistent mobile bottom chat bar */}
          {isMobile && (
            <div className="mobile-chat-bottom-bar" onClick={() => setShowMobileChat(true)}>
              <div className="mobile-chat-preview">
                <MessageSquare size={14} className="inline-icon text-glow" />
                <span className="preview-text">
                  {lastChatMessage
                    ? `${lastChatMessage.kind === 'meta.user_message' ? 'User' : 'Bot'}: ${lastChatMessage.payload?.text || ''}`
                    : 'Open Chat Console...'}
                </span>
              </div>
              <div className="mobile-chat-input-indicator">
                <span>Tap to Chat</span>
              </div>
            </div>
          )}
        </div>

        {/* Sidebar right (desktop only) */}
        {!isMobile && (
          <aside className="sidebar-pane">
            <SessionPane
              sessionId={sessionId}
              isConnected={isConnected}
              eventCount={events.length}
              studios={studios}
              loadedStudios={replayState.loadedStudios}
              onToggleStudio={handleToggleStudio}
              onNewSession={() => {
                const freshSession = 'session_' + Math.random().toString(36).substr(2, 9);
                setSessionId(freshSession);
              }}
              onLoadSession={setSessionId}
            />
            <div style={{ height: '200px', borderTop: '1px solid var(--border-color)' }}>
              <ChatPanel
                events={events}
                sessionId={sessionId}
                onSendMessage={handleSendMessage}
                chatInput={chatInput}
                setChatInput={setChatInput}
              />
            </div>
            {/* Atlas v2 Stage 0 (D4) — context-tracks chat surface (AC-S0-16).
                FL-Studio-mixer model: N named tracks, one model per track.
                Lives alongside the legacy chat-as-event-log panel; the two
                are not yet unified (Stage 5 may merge them once dogfood
                surfaces clearer UX patterns). */}
            <div style={{ height: '260px', borderTop: '1px solid var(--border-color)' }}>
              <ContextTracksPanel sessionId={sessionId} />
            </div>
          </aside>
        )}
      </div>

      {/* 4. Bottom Transport controls */}
      <TransportBar
        events={events}
        playheadIndex={playheadIndex}
        isLiveMode={isLiveMode}
        isPlaying={isPlaying}
        playbackSpeed={playbackSpeed}
        onPlayheadChange={setPlayheadIndex}
        onPlayingChange={setIsPlaying}
        onSpeedChange={setPlaybackSpeed}
        onJumpToLive={jumpToLive}
      />

      {/* Mobile Drawer Overlay */}
      {isMobile && showMobileDrawer && (
        <div className="mobile-drawer-backdrop" onClick={() => setShowMobileDrawer(false)}>
          <div className="mobile-drawer-sheet" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-header">
              <span className="monospace">SESSION RACK</span>
              <button type="button" className="drawer-close" onClick={() => setShowMobileDrawer(false)}>
                &times;
              </button>
            </div>
            <div className="drawer-body">
              <SessionPane
                sessionId={sessionId}
                isConnected={isConnected}
                eventCount={events.length}
                studios={studios}
                loadedStudios={replayState.loadedStudios}
                onToggleStudio={handleToggleStudio}
                onNewSession={() => {
                  const freshSession = 'session_' + Math.random().toString(36).substr(2, 9);
                  setSessionId(freshSession);
                  setShowMobileDrawer(false);
                }}
                onLoadSession={(id) => {
                  setSessionId(id);
                  setShowMobileDrawer(false);
                }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Mobile Chat Overlay */}
      {isMobile && showMobileChat && (
        <div className="mobile-chat-overlay">
          <ChatPanel
            events={events}
            sessionId={sessionId}
            onSendMessage={handleSendMessage}
            chatInput={chatInput}
            setChatInput={setChatInput}
            onCloseMobile={() => setShowMobileChat(false)}
            isMobile={true}
          />
        </div>
      )}

      {/* Mobile Floating Action Button (FAB) */}
      {isMobile && !showMobileDrawer && !showMobileChat && (
        <button
          type="button"
          className="mobile-fab"
          onClick={() => setShowMobileDrawer(true)}
          title="Open Studios List"
        >
          <Layers size={20} />
        </button>
      )}

      {/* Atlas error console — fixed bottom-right, Ctrl+` to toggle */}
      <AtlasConsole sessionId={sessionId} />

      {/* 5. Configuration Settings Modal */}
      {showConfig && (
        <div className="config-modal-overlay">
          <form onSubmit={handleConfigSave} className="config-modal">
            <h2>Connection Settings</h2>
            
            <div className="form-group">
              <label>Backend API Base URL</label>
              <input
                type="text"
                value={configUrl}
                onChange={(e) => setConfigUrl(e.target.value)}
                required
                className="sandbox-input"
              />
            </div>

            <div className="form-group">
              <p style={{ fontSize: '11px', color: 'var(--color-text-muted)', lineHeight: '1.4' }}>
                Agent key is set via <code>VITE_AGENT_KEY</code> in a <code>.env</code> file. Restart Vite after editing.
              </p>
            </div>

            <div className="config-actions">
              <button
                type="button"
                className="control-btn"
                style={{ width: 'auto' }}
                onClick={() => setShowConfig(false)}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="sandbox-submit-btn"
                style={{ width: 'auto' }}
              >
                Save & Reload
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
