
import React, { useState, useEffect, useRef, useCallback } from 'react';
import { SendIcon, BotIcon, UserIcon } from './Icons';
import { sendMessage, fetchMessages, suggestEdges, analyzeRelationships, createEdge } from '../services/apiClient';
import { connectWebSocket, isEventEnvelope } from '../services/websocket';
import type { ApiMessage, AppContext } from '../types';
import type { WebSocketMessage } from '../services/websocket';
import type { EdgeSuggestion, EdgeSuggestionResponse, EdgeAnalysisResponse } from '../services/apiClient';

interface ChatPanelProps {
  context: Partial<AppContext>;
  onHighlightNodes: (nodeIds: string[]) => void;
}

const ChatPanel: React.FC<ChatPanelProps> = ({ context, onHighlightNodes }) => {
  const [messages, setMessages] = useState<ApiMessage[]>([]);
  const [input, setInput] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [suggestions, setSuggestions] = useState<EdgeSuggestion[]>([]);
  const [analysis, setAnalysis] = useState<string | null>(null);
  const [isLoadingSuggestions, setIsLoadingSuggestions] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const loadMessages = useCallback(async () => {
    try {
      const data = await fetchMessages();
      setMessages(data.messages.sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()));
    } catch (error) {
      console.error("Failed to load messages", error);
    }
  }, []);

  useEffect(() => {
    loadMessages();
    
    const ws = connectWebSocket((data: WebSocketMessage) => {
      // Stage 5+7: ignore legacy bare-dict frames AND ignore the legacy
      // `claude_response` envelope — during Stage 7's dual-event-type
      // transition the backend emits BOTH event types for the same
      // logical chat. We accept only `agent_response` so each message
      // appears exactly once in the UI. Stage 9 will retire the
      // claude_response broadcast and (separately) the bare-dict frames.
      if (!isEventEnvelope(data) || data.event_type !== 'agent_response') {
        return;
      }
      const payload = data.payload as {
        agent_id?: string;
        message: string;
        highlight_nodes?: string[];
        action_required?: boolean;
        timestamp?: string;
      };
      const newMessage: ApiMessage = {
        sender: 'claude',
        message: payload.message,
        highlight_nodes: payload.highlight_nodes || [],
        timestamp: payload.timestamp || data.timestamp,
        agent_id: payload.agent_id ?? null,
      };
      setMessages(prev => [...prev, newMessage]);

      if (payload.highlight_nodes && payload.highlight_nodes.length > 0) {
        onHighlightNodes(payload.highlight_nodes);
      }
    });

    return () => {
      ws.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  
  const handleSend = async () => {
    if (input.trim() === '' || isSending) return;

    const userMessage: ApiMessage = {
      sender: 'user',
      message: input.trim(),
      timestamp: new Date().toISOString(),
    };

    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setIsSending(true);

    try {
      await sendMessage(userMessage.message, context);
      // We don't add the claude response here, as it will come via WebSocket
    } catch (error) {
      console.error('Failed to send message:', error);
      const errorMessage: ApiMessage = {
        sender: 'claude',
        message: 'Sorry, I encountered an error. Please try again.',
        timestamp: new Date().toISOString(),
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsSending(false);
    }
  };

  // META-KILLER-FEATURE: Edge Suggestion Handler
  const handleSuggestEdges = async () => {
    if (!context.selected_nodes || context.selected_nodes.length < 2) return;

    setIsLoadingSuggestions(true);
    setShowSuggestions(true);

    try {
      const response: EdgeSuggestionResponse = await suggestEdges({
        node_ids: context.selected_nodes,
        user_question: input.trim() || undefined,
        ai_provider: 'gemini',
        max_suggestions: 5
      });

      setSuggestions(response.suggestions);
      setAnalysis(null);

      // Add system message about suggestions
      const systemMessage: ApiMessage = {
        sender: 'claude',
        message: `Found ${response.suggestions.length} edge suggestions between ${response.node_count} selected nodes.`,
        timestamp: new Date().toISOString(),
      };
      setMessages(prev => [...prev, systemMessage]);

    } catch (error) {
      console.error('Failed to get edge suggestions:', error);
      const errorMessage: ApiMessage = {
        sender: 'claude',
        message: 'Failed to generate edge suggestions. Please try again.',
        timestamp: new Date().toISOString(),
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoadingSuggestions(false);
    }
  };

  // META-KILLER-FEATURE: Relationship Analysis Handler
  const handleAnalyzeRelationships = async () => {
    if (!context.selected_nodes || context.selected_nodes.length < 1) return;

    setIsLoadingSuggestions(true);
    setShowSuggestions(true);

    try {
      const response: EdgeAnalysisResponse = await analyzeRelationships({
        node_ids: context.selected_nodes,
        analysis_type: 'relationships',
        context: input.trim() || undefined
      });

      setSuggestions(response.suggestions);
      setAnalysis(response.analysis);

      // Add analysis message
      const analysisMessage: ApiMessage = {
        sender: 'claude',
        message: response.analysis,
        timestamp: new Date().toISOString(),
      };
      setMessages(prev => [...prev, analysisMessage]);

    } catch (error) {
      console.error('Failed to analyze relationships:', error);
      const errorMessage: ApiMessage = {
        sender: 'claude',
        message: 'Failed to analyze relationships. Please try again.',
        timestamp: new Date().toISOString(),
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoadingSuggestions(false);
    }
  };

  // META-KILLER-FEATURE: Create Edge from Suggestion
  const handleCreateEdge = async (suggestion: EdgeSuggestion) => {
    try {
      const proposal = await createEdge({
        from_node: suggestion.from_node,
        to_node: suggestion.to_node,
        type: suggestion.edge_type,
        description: suggestion.description
      });

      // Add proposal message. The new KG Studio contract requires approval before graph mutation.
      const successMessage: ApiMessage = {
        sender: 'claude',
        message: `Created proposal ${proposal.id}: ${suggestion.edge_type} (${suggestion.from_node} → ${suggestion.to_node}). Review it in the AI panel before applying.`,
        timestamp: new Date().toISOString(),
      };
      setMessages(prev => [...prev, successMessage]);

      // Remove the proposal from the suggestion list to avoid duplicate proposals.
      setSuggestions(prev => prev.filter(s =>
        s.from_node !== suggestion.from_node ||
        s.to_node !== suggestion.to_node ||
        s.edge_type !== suggestion.edge_type
      ));

    } catch (error) {
      console.error('Failed to create edge:', error);
      const errorMessage: ApiMessage = {
        sender: 'claude',
        message: 'Failed to create edge. Please try again.',
        timestamp: new Date().toISOString(),
      };
      setMessages(prev => [...prev, errorMessage]);
    }
  };

  const selectedCount = context.selected_nodes?.length || 0;

  return (
    <div className="flex flex-col h-full bg-gray-800 text-white">
      {/* Header with Selected Nodes Indicator */}
      <div className="p-4 border-b border-gray-700">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-semibold">Collaboration Workspace</h2>
          {selectedCount > 0 && (
            <div className="text-sm bg-purple-600 px-3 py-1 rounded-full">
              {selectedCount} node{selectedCount > 1 ? 's' : ''} selected
            </div>
          )}
        </div>

        {/* META-KILLER-FEATURE: Quick Actions */}
        {selectedCount > 0 && (
          <div className="mt-3 flex gap-2">
            <button
              onClick={handleSuggestEdges}
              disabled={selectedCount < 2 || isLoadingSuggestions}
              className="flex-1 px-3 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-colors"
            >
              {isLoadingSuggestions ? 'Loading...' : `Suggest Edges (${selectedCount})`}
            </button>
            <button
              onClick={handleAnalyzeRelationships}
              disabled={isLoadingSuggestions}
              className="flex-1 px-3 py-2 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-colors"
            >
              Analyze Relationships
            </button>
          </div>
        )}
      </div>

      {/* Suggestions Panel */}
      {showSuggestions && suggestions.length > 0 && (
        <div className="border-b border-gray-700 bg-gray-900 p-4 max-h-64 overflow-y-auto">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-purple-400">AI Edge Suggestions</h3>
            <button
              onClick={() => setShowSuggestions(false)}
              className="text-gray-400 hover:text-white text-xs"
            >
              Hide
            </button>
          </div>
          <div className="space-y-2">
            {suggestions.map((suggestion, idx) => (
              <div
                key={idx}
                className="bg-gray-800 border border-gray-700 rounded-lg p-3 hover:border-purple-500 transition-colors cursor-pointer"
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="text-sm font-medium text-purple-300">
                      {suggestion.edge_type}
                    </div>
                    <div className="text-xs text-gray-400 mt-1">
                      {suggestion.from_node} → {suggestion.to_node}
                    </div>
                    <div className="text-sm text-gray-300 mt-2">
                      {suggestion.description}
                    </div>
                    <div className="text-xs text-gray-500 mt-2 italic">
                      {suggestion.reasoning}
                    </div>
                  </div>
                  <div className="ml-3">
                    <div className={`px-2 py-1 rounded text-xs font-medium ${
                      suggestion.confidence >= 0.8 ? 'bg-green-900 text-green-300' :
                      suggestion.confidence >= 0.6 ? 'bg-yellow-900 text-yellow-300' :
                      'bg-gray-700 text-gray-400'
                    }`}>
                      {Math.round(suggestion.confidence * 100)}%
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => handleCreateEdge(suggestion)}
                  className="mt-3 w-full px-3 py-1 bg-purple-600 hover:bg-purple-700 rounded text-xs font-medium transition-colors"
                >
                  Propose Edge
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map((msg, i) => (
          <div key={i} className={`flex items-start gap-3 ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
             {msg.sender === 'claude' && <div className="p-2 bg-purple-600 rounded-full"><BotIcon className="w-5 h-5" /></div>}
            <div className={`max-w-md p-3 rounded-lg ${msg.sender === 'user' ? 'bg-blue-600 rounded-br-none' : 'bg-gray-700 rounded-bl-none'}`}>
              <p className="text-sm">{msg.message}</p>
              {msg.highlight_nodes && msg.highlight_nodes.length > 0 && (
                 <div className="mt-2 text-xs text-gray-400">
                    <span className="font-bold">Mentioned Nodes:</span> {msg.highlight_nodes.join(', ')}
                </div>
              )}
            </div>
             {msg.sender === 'user' && <div className="p-2 bg-blue-600 rounded-full"><UserIcon className="w-5 h-5" /></div>}
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      <div className="p-4 border-t border-gray-700 bg-gray-800">
        <div className="flex items-center bg-gray-700 rounded-lg">
          <input
            type="text"
            className="flex-1 bg-transparent p-3 text-white placeholder-gray-400 focus:outline-none"
            placeholder="Ask about the graph..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && handleSend()}
            disabled={isSending}
          />
          <button 
            onClick={handleSend}
            disabled={isSending || input.trim() === ''}
            className="p-3 text-white disabled:text-gray-500 hover:text-blue-400 transition-colors"
          >
            <SendIcon className="w-5 h-5" />
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChatPanel;
