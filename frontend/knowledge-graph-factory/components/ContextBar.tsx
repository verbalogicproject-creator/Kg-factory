
import React, { useState, useEffect } from 'react';
import { fetchHealth, fetchNode } from '../services/apiClient';
import type { ApiNode } from '../types';

interface ContextBarProps {
  activeNodeId: string | null;
}

const ContextBar: React.FC<ContextBarProps> = ({ activeNodeId }) => {
  const [activeNode, setActiveNode] = useState<ApiNode | null>(null);
  const [healthStatus, setHealthStatus] = useState<{status: string, nodes: number, edges: number} | null>(null);

  useEffect(() => {
    if (activeNodeId) {
      fetchNode(activeNodeId)
        .then(setActiveNode)
        .catch(err => {
          console.error("Failed to fetch active node details", err);
          setActiveNode(null);
        });
    } else {
      setActiveNode(null);
    }
  }, [activeNodeId]);

  useEffect(() => {
    fetchHealth()
      .then(setHealthStatus)
      .catch(err => console.error("Failed to fetch health status", err));
  }, []);

  return (
    <div className="w-full bg-gray-900 border-b border-gray-700 p-2 flex items-center justify-between text-xs text-gray-400 z-20">
      <div className="flex items-center gap-4">
        <h1 className="text-sm font-bold text-white">Knowledge Graph Factory</h1>
         {healthStatus && (
          <div className="flex items-center gap-1">
            <div className={`w-2 h-2 rounded-full ${healthStatus.status === 'healthy' ? 'bg-green-500' : 'bg-red-500'}`}></div>
            <span>API Status: {healthStatus.status}</span>
             <span className="pl-2">| Nodes: {healthStatus.nodes} | Edges: {healthStatus.edges}</span>
          </div>
        )}
      </div>
      <div className="flex-1 text-center px-4 truncate">
        <span>Active Context: </span>
        {activeNode ? (
          <span className="font-semibold text-white bg-blue-600 px-2 py-1 rounded">{activeNode.name}</span>
        ) : (
          <span className="italic">None selected</span>
        )}
      </div>
      <div className="w-1/4"></div>
    </div>
  );
};

export default ContextBar;
