import { useState, useEffect, useRef } from 'react';
import type { SAGEvent } from '../types/sag';

export interface ReplayState {
  loadedStudios: string[];
  focusedNodeId: string | null;
  paneLayout: Record<string, any>;
  lastEventId: string | null;
}

export function useSessionReplay(events: SAGEvent[]) {
  const [playheadIndex, setPlayheadIndex] = useState<number | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState(1); // 0.5, 1, 2, 4
  const [replayState, setReplayState] = useState<ReplayState>({
    loadedStudios: [],
    focusedNodeId: null,
    paneLayout: {},
    lastEventId: null,
  });

  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // If playheadIndex is null or >= events.length - 1, we are in Live Mode
  const isLiveMode = playheadIndex === null || playheadIndex >= events.length - 1;

  // Recalculate state when events or playhead index changes
  useEffect(() => {
    const activeIndex = playheadIndex === null ? events.length - 1 : playheadIndex;
    
    const loadedStudiosSet = new Set<string>();
    let focusedNodeId: string | null = null;
    let paneLayout: Record<string, any> = {};
    let lastEventId: string | null = null;

    if (activeIndex >= 0 && activeIndex < events.length) {
      for (let i = 0; i <= activeIndex; i++) {
        const ev = events[i];
        lastEventId = ev.id;
        
        if (ev.kind === 'sag.studio_loaded' && ev.payload?.studio_id) {
          loadedStudiosSet.add(ev.payload.studio_id);
        } else if (ev.kind === 'sag.studio_unloaded' && ev.payload?.studio_id) {
          loadedStudiosSet.delete(ev.payload.studio_id);
        }

        if (ev.target_node) {
          focusedNodeId = ev.target_node;
        }
      }
    }

    // Use functional update with bail-out: if derived state is identical to
    // current state, return prev (same reference) so React skips re-rendering.
    // This prevents runaway re-renders if the effect fires with unchanged data.
    setReplayState((prev) => {
      const nextStudios = Array.from(loadedStudiosSet);
      if (
        prev.focusedNodeId === focusedNodeId &&
        prev.lastEventId === lastEventId &&
        prev.loadedStudios.join('\0') === nextStudios.join('\0')
      ) {
        return prev;
      }
      return { loadedStudios: nextStudios, focusedNodeId, paneLayout, lastEventId };
    });
  }, [events, playheadIndex]);

  // Autoplay handler
  useEffect(() => {
    if (isPlaying) {
      if (events.length === 0) {
        setIsPlaying(false);
        return;
      }

      // If we are at the end, reset to start or stop playing
      let currentIdx = playheadIndex === null ? events.length - 1 : playheadIndex;
      if (currentIdx >= events.length - 1) {
        // Wrap around or start from 0 if we were at the end
        currentIdx = -1;
      }

      const intervalMs = Math.max(200, 1000 / playbackSpeed);

      const nextTick = () => {
        setPlayheadIndex((prev) => {
          const prevIdx = prev === null ? events.length - 1 : prev;
          const nextIdx = prevIdx + 1;
          
          if (nextIdx >= events.length - 1) {
            setIsPlaying(false);
            return null; // Return to live edge and pause
          }
          
          timerRef.current = setTimeout(nextTick, intervalMs);
          return nextIdx;
        });
      };

      timerRef.current = setTimeout(nextTick, intervalMs);
    } else {
      if (timerRef.current) clearTimeout(timerRef.current);
    }

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [isPlaying, events.length, playbackSpeed]);

  return {
    replayState,
    isLiveMode,
    playheadIndex: playheadIndex === null ? events.length - 1 : playheadIndex,
    setPlayheadIndex,
    playbackSpeed,
    setPlaybackSpeed,
    isPlaying,
    setIsPlaying,
    jumpToLive: () => {
      setIsPlaying(false);
      setPlayheadIndex(null);
    },
  };
}
