
import React, { useState } from 'react';
import { saveSelectionSet, saveWorkflow, SelectionSet, WorkflowConnection } from '../services/apiClient';

interface WorkspaceToolbarProps {
  selectedNodes: string[];
  onClearSelection: () => void;
  onSaveSuccess?: (message: string) => void;
}

const WorkspaceToolbar: React.FC<WorkspaceToolbarProps> = ({
  selectedNodes,
  onClearSelection,
  onSaveSuccess
}) => {
  const [showSaveDialog, setShowSaveDialog] = useState(false);
  const [showWorkflowDialog, setShowWorkflowDialog] = useState(false);
  const [selectionName, setSelectionName] = useState('');
  const [selectionDescription, setSelectionDescription] = useState('');
  const [workflowName, setWorkflowName] = useState('');
  const [workflowType, setWorkflowType] = useState<'pipeline' | 'cluster' | 'template'>('pipeline');
  const [isSaving, setIsSaving] = useState(false);

  const handleSaveSelection = async () => {
    if (!selectionName.trim()) {
      alert('Please enter a name for the selection');
      return;
    }

    setIsSaving(true);
    try {
      const selection: Omit<SelectionSet, 'id' | 'created_at'> = {
        name: selectionName,
        description: selectionDescription || undefined,
        node_ids: selectedNodes,
      };

      await saveSelectionSet(selection);
      setShowSaveDialog(false);
      setSelectionName('');
      setSelectionDescription('');

      if (onSaveSuccess) {
        onSaveSuccess(`Selection "${selectionName}" saved with ${selectedNodes.length} nodes`);
      }
    } catch (error) {
      console.error('Failed to save selection:', error);
      alert('Failed to save selection. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleSaveWorkflow = async () => {
    if (!workflowName.trim()) {
      alert('Please enter a name for the workflow');
      return;
    }

    setIsSaving(true);
    try {
      const workflow: Omit<WorkflowConnection, 'id' | 'created_at'> = {
        name: workflowName,
        node_ids: selectedNodes,
        connection_type: workflowType,
        metadata: {
          created_from: 'workspace_toolbar',
          node_count: selectedNodes.length,
        },
      };

      await saveWorkflow(workflow);
      setShowWorkflowDialog(false);
      setWorkflowName('');
      setWorkflowType('pipeline');

      if (onSaveSuccess) {
        onSaveSuccess(`Workflow "${workflowName}" created with ${selectedNodes.length} nodes`);
      }
    } catch (error) {
      console.error('Failed to save workflow:', error);
      alert('Failed to save workflow. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  if (selectedNodes.length === 0) {
    return null;
  }

  return (
    <>
      <div className="absolute top-4 left-4 z-10 bg-gray-800 border border-gray-700 rounded-lg shadow-lg p-3 flex items-center gap-3">
        <div className="flex items-center gap-2 text-sm">
          <span className="text-gray-400">Selected:</span>
          <span className="font-semibold text-green-400">{selectedNodes.length}</span>
          <span className="text-gray-400">node{selectedNodes.length !== 1 ? 's' : ''}</span>
        </div>

        <div className="h-6 w-px bg-gray-700"></div>

        <button
          onClick={() => setShowSaveDialog(true)}
          className="px-3 py-1 bg-blue-600 hover:bg-blue-700 text-white text-sm rounded transition-colors"
        >
          Save Selection
        </button>

        <button
          onClick={() => setShowWorkflowDialog(true)}
          className="px-3 py-1 bg-purple-600 hover:bg-purple-700 text-white text-sm rounded transition-colors"
        >
          Create Workflow
        </button>

        <button
          onClick={onClearSelection}
          className="px-3 py-1 bg-gray-700 hover:bg-gray-600 text-white text-sm rounded transition-colors"
        >
          Clear
        </button>
      </div>

      {/* Save Selection Dialog */}
      {showSaveDialog && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-black bg-opacity-50">
          <div className="bg-gray-800 border border-gray-700 rounded-lg shadow-xl p-6 w-96">
            <h3 className="text-lg font-semibold mb-4 text-white">Save Selection</h3>

            <div className="space-y-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">Name *</label>
                <input
                  type="text"
                  value={selectionName}
                  onChange={(e) => setSelectionName(e.target.value)}
                  placeholder="e.g., Code Review Workflow Nodes"
                  className="w-full px-3 py-2 bg-gray-900 border border-gray-700 rounded text-white placeholder-gray-500 focus:outline-none focus:border-blue-500"
                  autoFocus
                />
              </div>

              <div>
                <label className="block text-sm text-gray-400 mb-1">Description</label>
                <textarea
                  value={selectionDescription}
                  onChange={(e) => setSelectionDescription(e.target.value)}
                  placeholder="Optional description"
                  rows={3}
                  className="w-full px-3 py-2 bg-gray-900 border border-gray-700 rounded text-white placeholder-gray-500 focus:outline-none focus:border-blue-500"
                />
              </div>

              <div className="text-sm text-gray-500">
                {selectedNodes.length} node{selectedNodes.length !== 1 ? 's' : ''} will be saved
              </div>

              <div className="flex gap-2 justify-end">
                <button
                  onClick={() => {
                    setShowSaveDialog(false);
                    setSelectionName('');
                    setSelectionDescription('');
                  }}
                  disabled={isSaving}
                  className="px-4 py-2 bg-gray-700 hover:bg-gray-600 text-white rounded transition-colors disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  onClick={handleSaveSelection}
                  disabled={isSaving || !selectionName.trim()}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded transition-colors disabled:opacity-50"
                >
                  {isSaving ? 'Saving...' : 'Save'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Create Workflow Dialog */}
      {showWorkflowDialog && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-black bg-opacity-50">
          <div className="bg-gray-800 border border-gray-700 rounded-lg shadow-xl p-6 w-96">
            <h3 className="text-lg font-semibold mb-4 text-white">Create Workflow</h3>

            <div className="space-y-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">Workflow Name *</label>
                <input
                  type="text"
                  value={workflowName}
                  onChange={(e) => setWorkflowName(e.target.value)}
                  placeholder="e.g., Web Component Generation Pipeline"
                  className="w-full px-3 py-2 bg-gray-900 border border-gray-700 rounded text-white placeholder-gray-500 focus:outline-none focus:border-purple-500"
                  autoFocus
                />
              </div>

              <div>
                <label className="block text-sm text-gray-400 mb-1">Workflow Type</label>
                <select
                  value={workflowType}
                  onChange={(e) => setWorkflowType(e.target.value as 'pipeline' | 'cluster' | 'template')}
                  className="w-full px-3 py-2 bg-gray-900 border border-gray-700 rounded text-white focus:outline-none focus:border-purple-500"
                >
                  <option value="pipeline">Pipeline (Sequential)</option>
                  <option value="cluster">Cluster (Related Nodes)</option>
                  <option value="template">Template (Reusable Pattern)</option>
                </select>
              </div>

              <div className="text-sm text-gray-500">
                {selectedNodes.length} node{selectedNodes.length !== 1 ? 's' : ''} in workflow
              </div>

              <div className="flex gap-2 justify-end">
                <button
                  onClick={() => {
                    setShowWorkflowDialog(false);
                    setWorkflowName('');
                    setWorkflowType('pipeline');
                  }}
                  disabled={isSaving}
                  className="px-4 py-2 bg-gray-700 hover:bg-gray-600 text-white rounded transition-colors disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  onClick={handleSaveWorkflow}
                  disabled={isSaving || !workflowName.trim()}
                  className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded transition-colors disabled:opacity-50"
                >
                  {isSaving ? 'Creating...' : 'Create'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
};

export default WorkspaceToolbar;
