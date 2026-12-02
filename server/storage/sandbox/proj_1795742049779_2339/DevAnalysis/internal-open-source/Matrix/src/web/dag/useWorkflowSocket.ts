import { useEffect, useState } from 'react';
import type { ProcessTraceEvent, SearchTraceEvent } from './types.js';

export interface LiveNodeState {
  status: string;
  error: string | null;
  updatedAt: string;
}

const MAX_TRACE_EVENTS = 100;
const MAX_PROCESS_TRACE_EVENTS = 500;
const RECONNECT_DELAY_MS = 3000;

/** Connects to the loopback websocket the results server exposes at /ws and tracks live DAG node
 * status + WIQL "test query" counts pushed while the workflow is actually running. Reconnects with a
 * fixed backoff on drop/failure so the "Live"/"Offline" indicator recovers once the backend comes back,
 * instead of staying stuck offline for the rest of the page's life after a single disconnect. */
export function useWorkflowSocket() {
  const [liveNodeStates, setLiveNodeStates] = useState<Record<string, LiveNodeState>>({});
  const [wiqlCount, setWiqlCount] = useState<number | null>(null);
  const [wiqlCounts, setWiqlCounts] = useState<Record<string, number>>({});
  const [connected, setConnected] = useState(false);
  const [traceEvents, setTraceEvents] = useState<SearchTraceEvent[]>([]);
  const [processTraceEvents, setProcessTraceEvents] = useState<ProcessTraceEvent[]>([]);

  useEffect(() => {
    let cancelled = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout>;

    const connect = () => {
      if (cancelled) return;
      const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
      socket = new WebSocket(`${protocol}://${window.location.host}/ws`);

      socket.onopen = () => setConnected(true);
      socket.onclose = () => {
        setConnected(false);
        if (!cancelled) reconnectTimer = setTimeout(connect, RECONNECT_DELAY_MS);
      };
      socket.onerror = () => socket?.close();
      socket.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          if (message.type === 'node-state') {
            setLiveNodeStates((prev) => ({
              ...prev,
              [message.nodeName]: { status: message.status, error: message.error ?? null, updatedAt: new Date().toISOString() },
            }));
            if (message.nodeName === 'search-azure-devops' && message.status === 'running') setTraceEvents([]);
          } else if (message.type === 'wiql-count') {
            setWiqlCount(message.count);
            setWiqlCounts((prev) => ({ ...prev, [message.nodeName]: message.count }));
          } else if (message.type === 'search-trace') {
            const { type: _type, ...traceEvent } = message;
            setTraceEvents((prev) => [...prev, traceEvent as SearchTraceEvent].slice(-MAX_TRACE_EVENTS));
          } else if (message.type === 'process-trace') {
            const { type: _type, ...traceEvent } = message;
            setProcessTraceEvents((prev) => [...prev, traceEvent as ProcessTraceEvent].slice(-MAX_PROCESS_TRACE_EVENTS));
          }
        } catch {
          // ignore malformed frames
        }
      };
    };

    connect();
    return () => { cancelled = true; clearTimeout(reconnectTimer); socket?.close(); };
  }, []);

  return { liveNodeStates, wiqlCount, wiqlCounts, connected, traceEvents, processTraceEvents };
}
