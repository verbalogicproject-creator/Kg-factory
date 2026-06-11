import React, { useState } from 'react';
import { Power, RefreshCw, Plus, CheckCircle, AlertTriangle } from 'lucide-react';
import type { StudioInfo } from '../types/nof';

interface SessionPaneProps {
  sessionId: string;
  isConnected: boolean;
  eventCount: number;
  studios: StudioInfo[];
  loadedStudios: string[];
  onToggleStudio: (studioId: string) => Promise<void>;
  onNewSession: () => void;
  onLoadSession: (id: string) => void;
}

export const SessionPane: React.FC<SessionPaneProps> = ({
  sessionId,
  isConnected,
  eventCount,
  studios,
  loadedStudios,
  onToggleStudio,
  onNewSession,
  onLoadSession,
}) => {
  const [sessionInput, setSessionInput] = useState('');
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const handleToggle = async (id: string) => {
    setTogglingId(id);
    try {
      await onToggleStudio(id);
    } catch (err) {
      console.error('Toggle studio failed:', err);
    } finally {
      setTogglingId(null);
    }
  };

  const handleSessionSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (sessionInput.trim()) {
      onLoadSession(sessionInput.trim());
      setSessionInput('');
    }
  };

  return (
    <div className="session-pane">
      <div className="pane-section">
        <h3>Session Status</h3>
        <div className="status-grid">
          <div className="status-item">
            <span className="status-label">Connection:</span>
            <span className={`status-value ${isConnected ? 'healthy' : 'disconnected'}`}>
              {isConnected ? (
                <>
                  <CheckCircle size={12} className="inline-icon" /> Connected
                </>
              ) : (
                <>
                  <AlertTriangle size={12} className="inline-icon animate-flash" /> Reconnecting
                </>
              )}
            </span>
          </div>
          <div className="status-item">
            <span className="status-label">Events:</span>
            <span className="status-value monospace">{eventCount}</span>
          </div>
          <div className="status-item session-id-row">
            <span className="status-label">Session ID:</span>
            <span className="status-value monospace" title={sessionId}>
              {sessionId.slice(0, 12)}...
            </span>
          </div>
        </div>

        <div className="session-actions">
          <button className="control-btn" onClick={onNewSession}>
            <Plus size={14} /> New Session
          </button>
          
          <form onSubmit={handleSessionSubmit} className="session-load-form">
            <input
              type="text"
              placeholder="Enter Session ID..."
              value={sessionInput}
              onChange={(e) => setSessionInput(e.target.value)}
              className="session-input monospace"
            />
            <button type="submit" className="control-btn-icon" title="Load Session">
              <RefreshCw size={14} />
            </button>
          </form>
        </div>
      </div>

      <div className="pane-section fill-section">
        <h3>Studios (DAW Rack)</h3>
        <div className="studio-list">
          {studios.map((studio) => {
            const isLoaded = loadedStudios.includes(studio.studio_id);
            const isToggling = togglingId === studio.studio_id;

            return (
              <div
                key={studio.studio_id}
                className={`studio-rack-card ${isLoaded ? 'loaded' : ''} ${
                  studio.manifest_status === 'missing' ? 'corrupt' : ''
                }`}
              >
                <div className="rack-header">
                  <div className="rack-info">
                    <span className="rack-title monospace">{studio.display_name}</span>
                    <span className="rack-path monospace">{studio.directory}</span>
                  </div>
                  <button
                    className={`power-toggle ${isLoaded ? 'on' : 'off'} ${
                      isToggling ? 'animating' : ''
                    }`}
                    onClick={() => handleToggle(studio.studio_id)}
                    disabled={isToggling}
                    title={isLoaded ? 'Unload Studio' : 'Load Studio'}
                  >
                    <Power size={12} />
                    <span>{isLoaded ? 'UNLOAD' : 'LOAD'}</span>
                  </button>
                </div>
                <div className="rack-body">
                  <p className="rack-desc">{studio.description}</p>
                  <div className="rack-metadata">
                    <span className={`manifest-badge ${studio.manifest_status}`}>
                      Manifest: {studio.manifest_status}
                    </span>
                    {studio.registered && (
                      <span className="registered-badge">Registered Namespace</span>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
          {studios.length === 0 && (
            <div className="empty-state">No studios discovered in modules/</div>
          )}
        </div>
      </div>
    </div>
  );
};
