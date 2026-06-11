import { useState, useCallback } from 'react';
import { deicticQuery } from '../api/sag';
import type { SAGEvent } from '../types/sag';

export interface ResolvedReferent {
  textPattern: string;
  shortcut: string;
  args?: Record<string, any>;
  event: SAGEvent | null;
  displayLabel: string;
}

export function useDeicticResolve(sessionId: string) {
  const [resolved, setResolved] = useState<ResolvedReferent | null>(null);
  const [isResolving, setIsResolving] = useState(false);

  const resolveDeicticPhrase = useCallback(
    async (text: string): Promise<ResolvedReferent | null> => {
      const lower = text.toLowerCase().trim();

      let shortcut = '';
      let args: Record<string, any> | undefined;
      let textPattern = '';
      let displayLabel = '';

      // Match patterns
      if (
        lower.includes('the node i just touched') ||
        lower.includes('node i just touched') ||
        lower.includes('the last node') ||
        lower.includes('last touch') ||
        lower === 'that one' ||
        lower === 'that'
      ) {
        shortcut = 'last_touch';
        textPattern = 'last touched node';
        displayLabel = 'Last Touched Node';
      } else if (
        lower.includes('previous node') ||
        lower.includes('the second-to-last node') ||
        lower.includes('second to last node')
      ) {
        shortcut = 'nth_last_touch';
        args = { n: 2 };
        textPattern = 'previous node';
        displayLabel = 'Second-to-Last Node';
      } else if (
        lower.includes('previous result') ||
        lower.includes('the previous result') ||
        lower.includes('last response') ||
        lower.includes('assistant response')
      ) {
        shortcut = 'last_touch_of_kind';
        args = { kind: 'meta.assistant_message' };
        textPattern = 'previous result';
        displayLabel = 'Last Assistant Message';
      } else if (
        lower.includes('my last message') ||
        lower.includes('the last message i sent')
      ) {
        shortcut = 'last_touch_of_kind';
        args = { kind: 'meta.user_message' };
        textPattern = 'last message';
        displayLabel = 'My Last Message';
      }

      if (!shortcut) {
        setResolved(null);
        return null;
      }

      setIsResolving(true);
      try {
        const queryObj = args ? { shortcut, args } : { shortcut };
        const response = await deicticQuery(queryObj, sessionId);
        const event = response.events && response.events.length > 0 ? response.events[0] : null;

        let nodeLabel = '';
        if (event) {
          nodeLabel = event.target_node || event.source_node || event.id.slice(0, 8);
        }

        const result: ResolvedReferent = {
          textPattern,
          shortcut,
          args,
          event,
          displayLabel: event
            ? `${displayLabel} (${nodeLabel})`
            : `${displayLabel} (Not Found)`,
        };

        setResolved(result);
        setIsResolving(false);
        return result;
      } catch (err) {
        console.warn('Deictic resolution failed:', err);
        setIsResolving(false);
        setResolved(null);
        return null;
      }
    },
    [sessionId]
  );

  const clearResolved = useCallback(() => {
    setResolved(null);
  }, []);

  return {
    resolved,
    isResolving,
    resolveDeicticPhrase,
    clearResolved,
  };
}
