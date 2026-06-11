import React, { useState } from 'react';
import { BookOpen, Search, Code, Cpu, Tag } from 'lucide-react';
import type { SAGCatalogEntry } from '../types/sag';

interface BrowserPaneProps {
  catalog: SAGCatalogEntry[];
  loading: boolean;
}

export const BrowserPane: React.FC<BrowserPaneProps> = ({ catalog, loading }) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedKind, setSelectedKind] = useState<SAGCatalogEntry | null>(null);

  const filteredCatalog = catalog.filter(
    (item) =>
      item.kind.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.owner_studio.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="browser-pane">
      <div className="browser-header">
        <div className="search-wrapper">
          <Search size={14} className="search-icon" />
          <input
            type="text"
            placeholder="Filter catalog by kind..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="search-input"
          />
        </div>
      </div>

      <div className="browser-content">
        <div className="catalog-list">
          {loading ? (
            <div className="loading-state">Loading catalog...</div>
          ) : filteredCatalog.length === 0 ? (
            <div className="empty-state">No matching event kinds found</div>
          ) : (
            filteredCatalog.map((item) => (
              <button
                key={`${item.kind}-${item.schema_version}`}
                className={`catalog-item ${selectedKind?.kind === item.kind ? 'active' : ''}`}
                onClick={() => setSelectedKind(item)}
              >
                <div className="item-meta">
                  <span className="item-studio monospace">{item.owner_studio}</span>
                  <span className="item-version monospace">v{item.schema_version}</span>
                </div>
                <div className="item-kind monospace">{item.kind}</div>
              </button>
            ))
          )}
        </div>

        <div className="catalog-details">
          {selectedKind ? (
            <div className="details-container">
              <div className="detail-header">
                <h2>{selectedKind.kind}</h2>
                <div className="detail-meta">
                  <span className="badge">
                    <Cpu size={12} className="inline-icon" /> {selectedKind.owner_studio}
                  </span>
                  <span className="badge">
                    <Tag size={12} className="inline-icon" /> v{selectedKind.schema_version}
                  </span>
                </div>
              </div>

              <div className="detail-section">
                <h3>
                  <Code size={14} className="inline-icon" /> Payload Schema
                </h3>
                {selectedKind.payload_schema && Object.keys(selectedKind.payload_schema).length > 0 ? (
                  <pre className="schema-display code-block">
                    {JSON.stringify(selectedKind.payload_schema, null, 2)}
                  </pre>
                ) : (
                  <p className="no-schema-text">No payload fields (empty payload)</p>
                )}
              </div>

              <div className="detail-section">
                <h3>
                  <BookOpen size={14} className="inline-icon" /> User Intent Schema
                </h3>
                {selectedKind.intent_user_schema && Object.keys(selectedKind.intent_user_schema).length > 0 ? (
                  <pre className="schema-display code-block">
                    {JSON.stringify(selectedKind.intent_user_schema, null, 2)}
                  </pre>
                ) : (
                  <p className="no-schema-text">No constraints (free-form or null)</p>
                )}
              </div>

              <div className="detail-section">
                <h3>
                  <BookOpen size={14} className="inline-icon" /> AI Intent Schema
                </h3>
                {selectedKind.intent_ai_schema && Object.keys(selectedKind.intent_ai_schema).length > 0 ? (
                  <pre className="schema-display code-block">
                    {JSON.stringify(selectedKind.intent_ai_schema, null, 2)}
                  </pre>
                ) : (
                  <p className="no-schema-text">No constraints (free-form or null)</p>
                )}
              </div>
            </div>
          ) : (
            <div className="no-selection-state">
              <BookOpen size={32} />
              <p>Select an event kind from the list to view its validation schema</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
