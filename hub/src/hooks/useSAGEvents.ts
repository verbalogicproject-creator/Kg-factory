import { useState, useEffect, useRef, useMemo } from 'react';
import type { SAGEvent } from '../types/sag';
import { getEvents } from '../api/sag';
import { getBaseUrl } from '../api/client';
import { noteSagEvent } from '../lib/atlas-console';

export function useSAGEvents(sessionId: string) {
  const [events, setEvents] = useState<SAGEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isConnected, setIsConnected] = useState(false);

  const maxSequenceRef = useRef<number>(0);
  const eventsMapRef = useRef<Record<string, SAGEvent>>({});
  const pollingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const socketRef = useRef<WebSocket | null>(null);

  // Helper to add events and update max sequence
  const addEvents = (newEvents: SAGEvent[]) => {
    if (newEvents.length === 0) return;

    let updated = false;
    setEvents((prev) => {
      const next = [...prev];
      newEvents.forEach((ev) => {
        if (!eventsMapRef.current[ev.id]) {
          eventsMapRef.current[ev.id] = ev;
          next.push(ev);
          updated = true;
          if (ev.sequence > maxSequenceRef.current) {
            maxSequenceRef.current = ev.sequence;
          }
          // 2026-06-16 comprehensive-error cycle: feed each new event's
          // sequence into the breadcrumb ring buffer so any error that
          // fires soon after carries the context of what just happened.
          noteSagEvent(ev.sequence);
        }
      });

      if (!updated) return prev;
      // Sort oldest-first by sequence
      return next.sort((a, b) => a.sequence - b.sequence);
    });
  };

  // 1. Initial Load & Polling Fallback
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    const fetchInitial = async () => {
      try {
        const res = await getEvents(0, 500);
        if (!active) return;
        
        eventsMapRef.current = {};
        maxSequenceRef.current = 0;
        
        const initialEvents = res.events || [];
        addEvents(initialEvents);
        setLoading(false);
      } catch (err: any) {
        if (!active) return;
        setError(err.message || 'Failed to fetch events');
        setLoading(false);
      }
    };

    fetchInitial();

    // Setup polling every 800ms for live updates (catches sag.record_event changes)
    const poll = async () => {
      try {
        const res = await getEvents(maxSequenceRef.current, 100);
        if (active && res.events && res.events.length > 0) {
          addEvents(res.events);
        }
      } catch (err) {
        console.warn('Polling error:', err);
      }
      if (active) {
        pollingTimerRef.current = setTimeout(poll, 800);
      }
    };

    pollingTimerRef.current = setTimeout(poll, 800);

    return () => {
      active = false;
      if (pollingTimerRef.current) clearTimeout(pollingTimerRef.current);
    };
  }, [sessionId]);

  // 2. WebSocket Connection
  useEffect(() => {
    let active = true;
    const baseUrl = getBaseUrl();
    const wsProto = baseUrl.startsWith('https') ? 'wss' : 'ws';
    // Remove protocol and parse host
    const host = baseUrl.replace(/^https?:\/\//, '');
    const wsUrl = `${wsProto}://${host}/ws/collaboration`;

    const connectWS = () => {
      if (!active) return;

      console.log(`Connecting WebSocket to ${wsUrl}...`);
      const socket = new WebSocket(wsUrl);
      socketRef.current = socket;

      socket.onopen = () => {
        if (!active) return;
        console.log('WebSocket connection established.');
        setIsConnected(true);
      };

      socket.onmessage = (event) => {
        if (!active) return;
        try {
          const data = JSON.parse(event.data);
          // Check if it's an event broadcast
          if (data && data.id && typeof data.sequence === 'number') {
            addEvents([data]);
          } else if (data && data.type === 'event' && data.event) {
            addEvents([data.event]);
          } else if (data && data.type === 'context') {
            // Context message can contain current active items
            console.log('Received WebSocket context:', data.context);
          }
        } catch (err) {
          console.warn('Error parsing WS message:', err);
        }
      };

      socket.onerror = (err) => {
        console.warn('WebSocket error:', err);
      };

      socket.onclose = () => {
        if (!active) return;
        setIsConnected(false);
        console.log('WebSocket disconnected. Reconnecting in 3s...');
        setTimeout(connectWS, 3000);
      };
    };

    connectWS();

    return () => {
      active = false;
      if (socketRef.current) {
        socketRef.current.close();
      }
    };
  }, []);

  // Memoize filter so the returned reference only changes when the underlying
  // events state or sessionId changes — not on every App re-render.  Without
  // this, filter() returns a new array on every render, which triggers
  // useSessionReplay's useEffect([events,...]) every render → setReplayState
  // every render → infinite "Maximum update depth exceeded" loop.
  const sessionEvents = useMemo(
    () => events.filter((ev) => ev.session_id === sessionId),
    [events, sessionId],
  );

  return {
    events: sessionEvents,
    allEvents: events,
    loading,
    error,
    isConnected,
    refetch: async () => {
      try {
        const res = await getEvents(maxSequenceRef.current, 100);
        addEvents(res.events || []);
      } catch (err: any) {
        setError(err.message || 'Failed to refresh events');
      }
    },
  };
}
