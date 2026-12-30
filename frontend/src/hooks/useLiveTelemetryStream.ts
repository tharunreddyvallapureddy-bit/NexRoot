import { useEffect, useRef, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';

export interface LiveTelemetryEvent {
  type: 'telemetry_ingested' | 'incident_detected' | 'incident_resolved';
  timestamp: string;
  ingested_traces?: number;
  ingested_spans?: number;
  anomalies_count?: number;
  incident_id?: string | null;
  primary_root_cause?: string | null;
  severity?: string;
  resolved_count?: number;
}

export function useLiveTelemetryStream(onEvent: (event: LiveTelemetryEvent) => void) {
  const { firebaseUser, activeWorkspace } = useAuth();
  const [connected, setConnected] = useState(false);
  const [lastEventAt, setLastEventAt] = useState<string | null>(null);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (!firebaseUser || !activeWorkspace) {
      setConnected(false);
      return;
    }

    let es: EventSource | null = null;
    let cancelled = false;
    let retryTimer: number | null = null;

    const connect = async () => {
      try {
        const token = await firebaseUser.getIdToken();
        if (cancelled) return;
        const apiBase = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '');
        const url = `${apiBase}/telemetry/stream?token=${encodeURIComponent(token)}&org_id=${encodeURIComponent(
          activeWorkspace.organization_id
        )}`;
        es = new EventSource(url);

        es.addEventListener('connected', () => {
          if (!cancelled) setConnected(true);
        });

        es.onmessage = (msg) => {
          if (cancelled || !msg.data) return;
          try {
            const parsed = JSON.parse(msg.data) as LiveTelemetryEvent;
            setLastEventAt(parsed.timestamp || new Date().toISOString());
            onEventRef.current(parsed);
          } catch {
            // ignore non-JSON keepalives
          }
        };

        es.onerror = () => {
          if (!cancelled) {
            setConnected(false);
            es?.close();
            retryTimer = window.setTimeout(connect, 5000);
          }
        };
      } catch {
        if (!cancelled) {
          setConnected(false);
        }
      }
    };

    connect();

    return () => {
      cancelled = true;
      if (retryTimer) window.clearTimeout(retryTimer);
      es?.close();
      setConnected(false);
    };
  }, [firebaseUser, activeWorkspace?.organization_id]);

  return { connected, lastEventAt };
}
