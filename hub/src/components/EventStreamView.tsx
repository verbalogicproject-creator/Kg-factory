import React, { useState, useEffect, useRef } from 'react';
import { Search, Eye, Filter, ArrowDown, Sparkles, Activity } from 'lucide-react';
import type { SAGEvent } from '../types/sag';

interface EventStreamViewProps {
  events: SAGEvent[];
  onSendTestEvent?: () => void;
}

export const EventStreamView: React.FC<EventStreamViewProps> = ({ events, onSendTestEvent }) => {
  const [filterStudio, setFilterStudio] = useState('all');
  const [filterKind, setFilterKind] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [autoScroll, setAutoScroll] = useState(true);
  const [selectedEvent, setSelectedEvent] = useState<SAGEvent | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);

  // Auto scroll to bottom
  useEffect(() => {
    if (autoScroll && containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [events.length, autoScroll]);

  // Extract unique studios and kinds for filters
  const uniqueStudios = ['all', ...Array.from(new Set(events.map((ev) => ev.studio)))];
  const uniqueKinds = ['all', ...Array.from(new Set(events.map((ev) => ev.kind)))];

  // Filter and search events
  const filteredEvents = events.filter((ev) => {
    if (filterStudio !== 'all' && ev.studio !== filterStudio) return false;
    if (filterKind !== 'all' && ev.kind !== filterKind) return false;
    if (searchQuery.trim()) {
      const payloadStr = JSON.stringify(ev.payload || {}).toLowerCase();
      const kindStr = ev.kind.toLowerCase();
      const search = searchQuery.toLowerCase();
      return payloadStr.includes(search) || kindStr.includes(search);
    }
    return true;
  });

  if (events.length === 0) {
    return (
      <div className="mixer-empty-state">
        <Activity size={32} className="inline-icon text-glow" />
        <p>The event mixer is currently empty.</p>
        {onSendTestEvent && (
          <button type="button" className="sandbox-submit-btn" style={{ width: 'auto', marginTop: '12px' }} onClick={onSendTestEvent}>
            Send a Test Event
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="event-stream-view">
      <div className="stream-filters">
        <div className="filter-group">
          <Filter size={12} className="filter-icon" />
          <select
            value={filterStudio}
            onChange={(e) => setFilterStudio(e.target.value)}
            className="filter-select monospace"
          >
            <option value="all">All Studios</option>
            {uniqueStudios.filter((s) => s !== 'all').map((studio) => (
              <option key={studio} value={studio}>
                {studio}
              </option>
            ))}
          </select>

          <select
            value={filterKind}
            onChange={(e) => setFilterKind(e.target.value)}
            className="filter-select monospace"
          >
            <option value="all">All Kinds</option>
            {uniqueKinds.filter((k) => k !== 'all').map((kind) => (
              <option key={kind} value={kind}>
                {kind}
              </option>
            ))}
          </select>
        </div>

        <div className="search-group">
          <Search size={14} className="search-icon" />
          <input
            type="text"
            placeholder="Search payload content..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="search-input"
          />
        </div>

        <button
          className={`scroll-toggle-btn ${autoScroll ? 'active' : ''}`}
          onClick={() => setAutoScroll(!autoScroll)}
          title="Auto-scroll to latest event"
        >
          <ArrowDown size={14} /> Auto-Scroll
        </button>
      </div>

      <div className="stream-table-container" ref={containerRef}>
        <table className="stream-table">
          <thead>
            <tr>
              <th className="col-seq">Seq</th>
              <th className="col-time">Timestamp</th>
              <th className="col-studio">Studio</th>
              <th className="col-kind">Event Kind</th>
              <th className="col-payload">Payload Summary</th>
              <th className="col-action">Inspect</th>
            </tr>
          </thead>
          <tbody>
            {filteredEvents.map((ev) => (
              <tr key={ev.id} className="stream-row monospace">
                <td className="col-seq">{ev.sequence}</td>
                <td className="col-time">{new Date(ev.timestamp).toLocaleTimeString()}</td>
                <td className="col-studio">
                  <span className={`studio-tag studio-${ev.studio}`}>{ev.studio}</span>
                </td>
                <td className="col-kind">{ev.kind}</td>
                <td className="col-payload text-ellipsis">
                  {ev.payload ? JSON.stringify(ev.payload) : ''}
                </td>
                <td className="col-action">
                  <button className="inspect-row-btn" onClick={() => setSelectedEvent(ev)}>
                    <Eye size={12} />
                  </button>
                </td>
              </tr>
            ))}
            {filteredEvents.length === 0 && (
              <tr>
                <td colSpan={6} className="empty-row text-center">
                  No events match the active filters
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {selectedEvent && (
        <div className="event-modal-backdrop" onClick={() => setSelectedEvent(null)}>
          <div className="event-modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Event #{selectedEvent.sequence} Detail</h2>
              <button className="modal-close-btn" onClick={() => setSelectedEvent(null)}>
                &times;
              </button>
            </div>
            <div className="modal-body">
              <div className="event-details-grid">
                <div className="detail-item">
                  <span className="label">Event ID</span>
                  <span className="value monospace">{selectedEvent.id}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Trace ID</span>
                  <span className="value monospace">{selectedEvent.trace_id}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Caller ID</span>
                  <span className="value monospace">{selectedEvent.caller_id}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Source Node</span>
                  <span className="value monospace">{selectedEvent.source_node || 'null'}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Target Node</span>
                  <span className="value monospace">{selectedEvent.target_node || 'null'}</span>
                </div>
              </div>

              {selectedEvent.intent_user && (
                <div className="modal-intent-section user-intent">
                  <h3>
                    <Sparkles size={12} className="inline-icon text-glow" /> User Intent
                  </h3>
                  <pre className="code-block">{JSON.stringify(selectedEvent.intent_user, null, 2)}</pre>
                </div>
              )}

              {selectedEvent.intent_ai && (
                <div className="modal-intent-section ai-intent">
                  <h3>
                    <Sparkles size={12} className="inline-icon text-glow" /> AI Intent
                  </h3>
                  <pre className="code-block">{JSON.stringify(selectedEvent.intent_ai, null, 2)}</pre>
                </div>
              )}

              <div className="modal-json-section">
                <h3>Full Event Record</h3>
                <pre className="code-block">{JSON.stringify(selectedEvent, null, 2)}</pre>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
