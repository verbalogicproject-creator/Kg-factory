/**
 * ContextTracksPanel — the self-contained chat surface that backs
 * Stage 0's FL-Studio-mixer model (completion doc §2.1.B + AC-S0-16).
 *
 * Owns:
 * - The list of contexts for this session (loads on mount; auto-creates
 *   "default" if none exist — R8 mitigation).
 * - Which track is currently active.
 * - Per-track model selector state (Aria | Gemini | Claude).
 * - The message list for the active track (read on every track switch).
 * - The compose box. Sending appends to the active context.
 *
 * Claude-mode routing through claude-bridge is wired in D5; Stage 0
 * Aria-mode and Gemini-mode just record the message with the chosen
 * model_id (the chat surface promise is "the choice is recorded";
 * actual response generation is Stage 1 / a future iteration).
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Send } from 'lucide-react';
import {
  createContext as apiCreateContext,
  listContexts as apiListContexts,
  appendMessage as apiAppendMessage,
  readMessages as apiReadMessages,
  deleteContext as apiDeleteContext,
  type AtlasContext,
  type AtlasMessage,
} from '../../api/atlas';
import { ContextTracks } from './ContextTracks';
import { ModelSelector, type ModelId } from './ModelSelector';
import { handleClaudeMessage } from './claude-bridge';

export interface ContextTracksPanelProps {
  sessionId: string;
}

const DEFAULT_TRACK_NAME = 'default';

export function ContextTracksPanel({ sessionId }: ContextTracksPanelProps) {
  const [contexts, setContexts] = useState<AtlasContext[]>([]);
  const [activeContextId, setActiveContextId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AtlasMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  // Model per track — persisted in a ref-backed map so a track switch
  // doesn't lose your choice. Defaults to 'claude' (the only model
  // wired end-to-end in Stage 0).
  const modelByTrack = useRef(new Map<string, ModelId>());
  const [, forceRender] = useState(0);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const refreshContexts = useCallback(async () => {
    const { contexts: list } = await apiListContexts(sessionId);
    if (list.length === 0) {
      const created = await apiCreateContext({
        name: DEFAULT_TRACK_NAME,
        session_id: sessionId,
      });
      setContexts([created]);
      setActiveContextId(created.id);
    } else {
      setContexts(list);
      // Keep current active if still present; else pick most-recent.
      setActiveContextId((current) => {
        if (current && list.some((c) => c.id === current)) return current;
        return list[0]?.id ?? null;
      });
    }
  }, [sessionId]);

  useEffect(() => {
    void refreshContexts();
  }, [refreshContexts]);

  const refreshMessages = useCallback(async () => {
    if (!activeContextId) {
      setMessages([]);
      return;
    }
    const { messages: msgs } = await apiReadMessages(activeContextId);
    setMessages(msgs);
  }, [activeContextId]);

  useEffect(() => {
    void refreshMessages();
  }, [refreshMessages]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length]);

  const handleCreateTrack = useCallback(
    async (name: string) => {
      const created = await apiCreateContext({ name, session_id: sessionId });
      setContexts((cur) => [created, ...cur]);
      setActiveContextId(created.id);
    },
    [sessionId],
  );

  const handleDeleteTrack = useCallback(
    async (context_id: string) => {
      await apiDeleteContext(context_id);
      modelByTrack.current.delete(context_id);
      await refreshContexts();
    },
    [refreshContexts],
  );

  const activeModel: ModelId = useMemo(() => {
    if (!activeContextId) return 'claude';
    return modelByTrack.current.get(activeContextId) ?? 'claude';
  }, [activeContextId]);

  const handleModelChange = useCallback(
    (next: ModelId) => {
      if (!activeContextId) return;
      modelByTrack.current.set(activeContextId, next);
      // Force a re-render — Map mutation alone won't trigger one.
      forceRender((n) => n + 1);
    },
    [activeContextId],
  );

  const handleSend = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      const content = draft.trim();
      if (!content || !activeContextId || busy) return;
      setBusy(true);
      try {
        const userMessage = await apiAppendMessage(activeContextId, {
          role: 'user',
          content,
          model_id: activeModel,
        });
        setMessages((cur) => [...cur, userMessage]);
        setDraft('');
        // Route Claude-mode messages through the bridge so an assistant
        // reply is produced and persisted. Aria + Gemini modes just record
        // the user message in Stage 0 (Stage 1 / future iteration wires
        // their reply paths).
        if (activeModel === 'claude') {
          await handleClaudeMessage({
            context_id: activeContextId,
            session_id: sessionId,
            onAssistantReply: (msg) => setMessages((cur) => [...cur, msg]),
          });
        }
      } finally {
        setBusy(false);
      }
    },
    [draft, activeContextId, busy, activeModel, sessionId],
  );

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        minHeight: 240,
        background: '#0e1116',
        color: '#e8eef7',
        fontFamily: 'system-ui, -apple-system, sans-serif',
      }}
    >
      <ContextTracks
        contexts={contexts}
        activeContextId={activeContextId}
        onSelect={setActiveContextId}
        onCreateTrack={handleCreateTrack}
        onDeleteTrack={handleDeleteTrack}
      />
      <div
        style={{
          display: 'flex',
          gap: 8,
          alignItems: 'center',
          padding: 6,
          borderBottom: '1px solid #2a3a5e',
          background: '#1a1f2a',
          fontSize: 11,
        }}
      >
        <span style={{ opacity: 0.7 }}>Model:</span>
        <ModelSelector value={activeModel} onChange={handleModelChange} />
      </div>
      <div style={{ flex: 1, overflowY: 'auto', padding: 8 }}>
        {messages.length === 0 && (
          <div style={{ opacity: 0.5, fontSize: 12 }}>
            (no messages yet — type below to start the track)
          </div>
        )}
        {messages.map((m) => (
          <div
            key={m.id}
            style={{
              marginBottom: 8,
              padding: '6px 8px',
              borderRadius: 4,
              background: m.role === 'user' ? '#1a2a3a' : '#1a1f2a',
              border: '1px solid #2a3a5e',
            }}
          >
            <div
              style={{
                fontSize: 10,
                opacity: 0.7,
                marginBottom: 2,
                display: 'flex',
                justifyContent: 'space-between',
              }}
            >
              <span>{m.role}</span>
              {m.model_id && <span>via {m.model_id}</span>}
            </div>
            <div style={{ fontSize: 13, whiteSpace: 'pre-wrap' }}>
              {m.content}
            </div>
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>
      <form
        onSubmit={handleSend}
        style={{
          display: 'flex',
          gap: 4,
          padding: 6,
          borderTop: '1px solid #2a3a5e',
          background: '#1a1f2a',
        }}
      >
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={`type a message (track: ${activeModel})`}
          disabled={busy || !activeContextId}
          style={{
            flex: 1,
            background: '#0e1116',
            color: '#e8eef7',
            border: '1px solid #2a3a5e',
            borderRadius: 4,
            padding: '4px 8px',
            fontSize: 13,
          }}
        />
        <button
          type="submit"
          disabled={!draft.trim() || busy || !activeContextId}
          style={{
            background: '#4ea0ff',
            color: '#0e1116',
            border: 'none',
            borderRadius: 4,
            padding: '4px 10px',
            cursor: busy ? 'wait' : 'pointer',
          }}
          aria-label="send"
        >
          <Send size={14} />
        </button>
      </form>
    </div>
  );
}
