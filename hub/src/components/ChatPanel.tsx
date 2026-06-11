import React, { useState, useEffect, useRef } from 'react';
import { Send, Bot, User, ShieldAlert, Sparkles, X } from 'lucide-react';
import type { SAGEvent } from '../types/sag';
import { useDeicticResolve } from '../hooks/useDeicticResolve';

interface ChatPanelProps {
  events: SAGEvent[];
  sessionId: string;
  onSendMessage: (text: string, resolvedReferent: any | null) => Promise<void>;
  chatInput?: string;
  setChatInput?: (val: string) => void;
  onCloseMobile?: () => void;
  isMobile?: boolean;
}

export const ChatPanel: React.FC<ChatPanelProps> = ({
  events,
  sessionId,
  onSendMessage,
  chatInput: propChatInput,
  setChatInput: propSetChatInput,
  onCloseMobile,
  isMobile = false,
}) => {
  const [localChatInput, setLocalChatInput] = useState('');
  const chatInput = propChatInput !== undefined ? propChatInput : localChatInput;
  const setChatInput = propSetChatInput !== undefined ? propSetChatInput : setLocalChatInput;

  const [isSending, setIsSending] = useState(false);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);
  
  // Use the deictic resolve hook
  const { resolved, isResolving, resolveDeicticPhrase, clearResolved } =
    useDeicticResolve(sessionId);

  // Filter events down to user-facing chat / notices
  const chatEvents = events.filter((ev) =>
    ['meta.user_message', 'meta.assistant_message', 'meta.system_notice'].includes(ev.kind)
  );

  // Trigger deictic resolution check when user types
  useEffect(() => {
    const delayDebounce = setTimeout(() => {
      if (chatInput.trim().length > 3) {
        resolveDeicticPhrase(chatInput);
      } else {
        clearResolved();
      }
    }, 400); // 400ms debounce to avoid spamming the database

    return () => clearTimeout(delayDebounce);
  }, [chatInput, resolveDeicticPhrase, clearResolved]);

  // Scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatEvents.length]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim() || isSending) return;

    setIsSending(true);
    try {
      const referentData = resolved && resolved.event
        ? {
            node_id: resolved.event.target_node || resolved.event.source_node || null,
            event_id: resolved.event.id,
            kind: resolved.event.kind,
          }
        : null;

      await onSendMessage(chatInput.trim(), referentData);
      setChatInput('');
      clearResolved();
    } catch (err) {
      console.error('Failed to send message:', err);
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="chat-panel">
      {isMobile && onCloseMobile && (
        <div className="chat-mobile-header">
          <span className="monospace">CHAT CONSOLE</span>
          <button type="button" className="chat-mobile-close" onClick={onCloseMobile}>
            <X size={16} />
          </button>
        </div>
      )}
      <div className="chat-messages">
        {chatEvents.map((ev) => {
          const isUser = ev.kind === 'meta.user_message';
          const isSystem = ev.kind === 'meta.system_notice';

          if (isSystem) {
            const severity = ev.payload?.severity || 'info';
            return (
              <div key={ev.id} className={`system-notice ${severity}`}>
                <ShieldAlert size={12} className="notice-icon" />
                <span className="notice-text monospace">{ev.payload?.text}</span>
              </div>
            );
          }

          return (
            <div key={ev.id} className={`chat-bubble-wrapper ${isUser ? 'user' : 'assistant'}`}>
              <div className="bubble-avatar">
                {isUser ? <User size={14} /> : <Bot size={14} />}
              </div>
              <div className="chat-bubble">
                <div className="bubble-header">
                  <span className="bubble-sender monospace">{isUser ? 'User' : 'Assistant'}</span>
                  {ev.payload?.model && (
                    <span className="bubble-model monospace">({ev.payload.model})</span>
                  )}
                  <span className="bubble-time monospace">
                    {new Date(ev.timestamp).toLocaleTimeString()}
                  </span>
                </div>
                <div className="bubble-body">{ev.payload?.text}</div>
                {ev.payload?.resolved_referent && (
                  <div className="bubble-referent-chip">
                    <Sparkles size={10} />
                    Refers to: <span className="monospace">{ev.payload.resolved_referent.node_id}</span>
                  </div>
                )}
              </div>
            </div>
          );
        })}
        {chatEvents.length === 0 && (
          <div className="empty-state chat-empty">
            <Bot size={24} />
            <p>Session started. Ask a question or touch a node to begin.</p>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <form onSubmit={handleSubmit} className="chat-input-area">
        {resolved && (
          <div className="deictic-chip-banner">
            <span className="chip-label">
              <Sparkles size={12} className="inline-icon text-glow" /> Deictic Match:
            </span>
            <span className="chip-value monospace">{resolved.displayLabel}</span>
            <button type="button" className="chip-clear" onClick={clearResolved}>
              <X size={12} />
            </button>
          </div>
        )}

        <div className="input-row">
          <input
            type="text"
            placeholder={
              isResolving
                ? 'Resolving reference...'
                : 'Type a message (e.g. "set options on that node")...'
            }
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            disabled={isSending}
            className="chat-text-input"
          />
          <button
            type="submit"
            disabled={!chatInput.trim() || isSending}
            className="chat-send-btn"
          >
            <Send size={14} />
          </button>
        </div>
      </form>
    </div>
  );
};
