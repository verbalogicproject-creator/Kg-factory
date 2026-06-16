import React, { useMemo, useState, useEffect } from 'react';
import { getStudioManifest } from '../api/studios';
import { issueOperation } from '../api/sag';
import { NodeStudio, STUDIO_ID as NODE_STUDIO_ID } from '@modules/node-studio';
import { createNodeStudioClient } from '../lib/node-studio-client';
import {
  RagGraphPipelineStudio,
  RAG_GRAPH_PIPELINE_STUDIO_ID,
} from '@modules/rag-graph-pipeline';
import { createRagGraphPipelineClient } from '../lib/rag-graph-pipeline-client';
import {
  AgenticStudio,
  AGENTIC_STUDIO_STUDIO_ID,
} from '@modules/agentic-studio';
import { createAgenticStudioClient } from '../lib/agentic-studio-client';
import type { StudioManifest } from '../types/nof';
import { Code, Terminal, Play, AlertCircle, CheckCircle, HelpCircle } from 'lucide-react';

interface StudioPaneProps {
  studioId: string;
  sessionId: string;
  onOperationSuccess: () => void;
}

export const StudioPane: React.FC<StudioPaneProps> = ({
  studioId,
  sessionId,
  onOperationSuccess: _onOperationSuccess,
}) => {
  // Atlas v2 Stage 0 (D3) — node-studio gets its own renderer instead of
  // the manifest viewer + sandbox UI. The studio mounts its own canvas,
  // bootstraps the catalog + sag_studios row, and emits node_studio.*
  // events via the SagClient adapter.
  // The discovered directory name is 'node-studio' (hyphenated, filesystem-
  // friendly) but the SAG namespace is 'node_studio' (underscore required
  // by SAG kind regex [a-z][a-z0-9_]*). Accept both as the studio identity.
  const isNodeStudio = studioId === NODE_STUDIO_ID || studioId === 'node-studio';
  const nodeStudioClient = useMemo(
    () => (isNodeStudio ? createNodeStudioClient(sessionId) : null),
    [isNodeStudio, sessionId],
  );
  if (isNodeStudio && nodeStudioClient) {
    return (
      <div className="studio-pane-content" style={{ height: '100%', position: 'relative' }}>
        <NodeStudio client={nodeStudioClient} session_id={sessionId} />
      </div>
    );
  }

  // Stage 4 — rag-graph-pipeline gets its own renderer. Same hyphen/underscore
  // dual-accept pattern as node-studio: directory is rag-graph-pipeline,
  // SAG namespace is rag_graph_pipeline. Accept both as the studio identity.
  const isRagGraph =
    studioId === RAG_GRAPH_PIPELINE_STUDIO_ID || studioId === 'rag-graph-pipeline';
  const ragGraphClient = useMemo(
    () => (isRagGraph ? createRagGraphPipelineClient(sessionId) : null),
    [isRagGraph, sessionId],
  );
  if (isRagGraph && ragGraphClient) {
    return (
      <div className="studio-pane-content" style={{ height: '100%', position: 'relative' }}>
        <RagGraphPipelineStudio sagClient={ragGraphClient} session_id={sessionId} />
      </div>
    );
  }

  // Stage 5 — agentic-studio gets its own renderer. Same hyphen/underscore
  // dual-accept (directory is agentic-studio, SAG namespace is agentic_studio).
  const isAgentic =
    studioId === AGENTIC_STUDIO_STUDIO_ID || studioId === 'agentic-studio';
  const agenticClient = useMemo(
    () => (isAgentic ? createAgenticStudioClient(sessionId) : null),
    [isAgentic, sessionId],
  );
  if (isAgentic && agenticClient) {
    return (
      <div className="studio-pane-content" style={{ height: '100%', position: 'relative' }}>
        <AgenticStudio sagClient={agenticClient} session_id={sessionId} />
      </div>
    );
  }

  const [manifest, setManifest] = useState<StudioManifest | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Operation Sandbox Form State
  const [nodeId, setNodeId] = useState('');
  const [inputName, setInputName] = useState('');
  const [payloadText, setPayloadText] = useState('{\n  "value": 1\n}');
  const [intentUserText, setIntentUserText] = useState('{\n  "purpose": "test"\n}');
  const [intentAiText, setIntentAiText] = useState('{\n  "confidence": "high"\n}');
  const [sandboxResult, setSandboxResult] = useState<{
    success: boolean;
    message: string;
    event?: any;
  } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [activeTab, setActiveTab] = useState<'manifest' | 'sandbox'>('manifest');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    const loadManifest = async () => {
      try {
        const data = await getStudioManifest(studioId);
        if (!active) return;
        setManifest(data);
        if (data.manifest_status === 'informal' || data.manifest_status === 'missing') {
          setActiveTab('sandbox');
        } else {
          setActiveTab('manifest');
        }
        setLoading(false);
      } catch (err: any) {
        if (!active) return;
        setError(err.message || 'Failed to fetch studio manifest');
        setLoading(false);
      }
    };

    loadManifest();

    return () => {
      active = false;
    };
  }, [studioId]);

  const handleSandboxSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;

    setSubmitting(true);
    setSandboxResult(null);

    try {
      let payload = {};
      try {
        payload = JSON.parse(payloadText.trim());
      } catch {
        throw new Error('Invalid JSON in Payload field');
      }

      let intentUser = null;
      if (intentUserText.trim()) {
        try {
          intentUser = JSON.parse(intentUserText.trim());
        } catch {
          throw new Error('Invalid JSON in User Intent field');
        }
      }

      let intentAi = null;
      if (intentAiText.trim()) {
        try {
          intentAi = JSON.parse(intentAiText.trim());
        } catch {
          throw new Error('Invalid JSON in AI Intent field');
        }
      }

      const res = await issueOperation({
        target: {
          node_id: nodeId.trim() || undefined,
          studio: studioId,
        },
        input: inputName.trim(),
        payload,
        session_id: sessionId,
        intent_user: intentUser,
        intent_ai: intentAi,
      });

      setSandboxResult({
        success: true,
        message: `Operation call accepted. Event #${res.event.sequence} created.`,
        event: res.event,
      });

      _onOperationSuccess();
    } catch (err: any) {
      setSandboxResult({
        success: false,
        message: err.message || 'Operation call failed',
      });
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="studio-loading-state">
        <div className="spinner" />
        <p>Loading {studioId} manifest...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="studio-error-state">
        <AlertCircle size={24} className="error-icon" />
        <p>{error}</p>
      </div>
    );
  }

  return (
    <div className="studio-pane-content">
      <div className="studio-pane-tabs">
        <button
          className={`tab-btn ${activeTab === 'manifest' ? 'active' : ''}`}
          onClick={() => setActiveTab('manifest')}
        >
          <Code size={14} /> Manifest Source
        </button>
        <button
          className={`tab-btn ${activeTab === 'sandbox' ? 'active' : ''}`}
          onClick={() => setActiveTab('sandbox')}
        >
          <Terminal size={14} /> Operation Sandbox
        </button>
      </div>

      <div className="studio-pane-body">
        {activeTab === 'manifest' ? (
          <div className="manifest-viewer">
            <div className="manifest-meta-info">
              <span className="info-badge monospace">Status: {manifest?.manifest_status}</span>
              <span className="info-badge monospace">Path: {manifest?.manifest_path || 'None'}</span>
            </div>
            <pre className="raw-manifest-pre code-block">
              <code>{manifest?.raw_content || 'No manifest file found.'}</code>
            </pre>
          </div>
        ) : (
          <div className="operation-sandbox">
            <div className="sandbox-warning">
              <HelpCircle size={14} className="inline-icon text-glow" />
              <span>
                v1: studio dispatch is stubbed. Operation calls are recorded as facts; the studio will execute when v1.1 backend lands.
              </span>
            </div>

            <form onSubmit={handleSandboxSubmit} className="sandbox-form">
              <div className="form-row">
                <div className="form-group">
                  <label>Node ID</label>
                  <input
                    type="text"
                    placeholder="e.g. persona_node_42"
                    value={nodeId}
                    onChange={(e) => setNodeId(e.target.value)}
                    required
                    className="sandbox-input"
                  />
                </div>
                <div className="form-group">
                  <label>Input Name</label>
                  <input
                    type="text"
                    placeholder="e.g. set_temperature"
                    value={inputName}
                    onChange={(e) => setInputName(e.target.value)}
                    required
                    className="sandbox-input"
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Payload JSON</label>
                <textarea
                  value={payloadText}
                  onChange={(e) => setPayloadText(e.target.value)}
                  required
                  rows={4}
                  className="sandbox-textarea monospace"
                />
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>User Intent JSON (optional)</label>
                  <textarea
                    value={intentUserText}
                    onChange={(e) => setIntentUserText(e.target.value)}
                    rows={3}
                    className="sandbox-textarea monospace"
                  />
                </div>
                <div className="form-group">
                  <label>AI Intent JSON (optional)</label>
                  <textarea
                    value={intentAiText}
                    onChange={(e) => setIntentAiText(e.target.value)}
                    rows={3}
                    className="sandbox-textarea monospace"
                  />
                </div>
              </div>

              <button type="submit" disabled={submitting} className="sandbox-submit-btn">
                <Play size={14} /> {submitting ? 'Submitting...' : 'Issue Operation Call'}
              </button>
            </form>

            {sandboxResult && (
              <div className={`sandbox-result ${sandboxResult.success ? 'success' : 'failed'}`}>
                {sandboxResult.success ? (
                  <CheckCircle size={16} className="inline-icon" />
                ) : (
                  <AlertCircle size={16} className="inline-icon" />
                )}
                <span className="result-message">{sandboxResult.message}</span>
                {sandboxResult.event && (
                  <pre className="result-event code-block">
                    {JSON.stringify(sandboxResult.event, null, 2)}
                  </pre>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
