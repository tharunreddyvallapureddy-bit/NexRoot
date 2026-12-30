import axios from 'axios';
import type {
  FaultInjectionStatus,
  IncidentAnalysisOut,
  IncidentOut,
  MetricsResponse,
  OverviewResponse,
  ReplayResponse,
  ServiceOut,
  TimelineEvent,
  TopologyResponse,
  TraceDetail,
  TraceSummary,
} from '../types/api';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 15000,
});

export const nexrootApi = {
  getHealth: () => api.get('/health').then((r) => r.data),
  getOverview: () => api.get<OverviewResponse>('/overview').then((r) => r.data),
  getServices: () => api.get<ServiceOut[]>('/services').then((r) => r.data),
  getTopology: (telemetrySource?: string) =>
    api
      .get<TopologyResponse>('/topology', {
        params: telemetrySource ? { telemetry_source: telemetrySource } : undefined,
      })
      .then((r) => r.data),
  getMetrics: (serviceName?: string, limit = 100) =>
    api
      .get<MetricsResponse>('/metrics', {
        params: { ...(serviceName ? { service_name: serviceName } : {}), limit },
      })
      .then((r) => r.data),
  getTraces: (params?: { status?: string; telemetry_source?: string; is_complete?: boolean; service_name?: string }) =>
    api.get<TraceSummary[]>('/traces', { params }).then((r) => r.data),
  getTraceDetail: (traceId: string) =>
    api.get<TraceDetail>(`/traces/${traceId}`).then((r) => r.data),
  generateSynthetic: (count = 12, includeError = false) =>
    api.post('/traces/synthetic', { count, include_error_trace: includeError }).then((r) => r.data),
  getIncidents: () => api.get<IncidentOut[]>('/incidents').then((r) => r.data),
  analyzeCurrent: () => api.post<IncidentAnalysisOut | null>('/incidents/analyze').then((r) => r.data),
  getIncidentAnalysis: (incidentId: string) =>
    api.get<IncidentAnalysisOut>(`/incidents/${incidentId}/analysis`).then((r) => r.data),
  getIncidentTimeline: (incidentId: string, params?: { service_name?: string; event_type?: string }) =>
    api.get<TimelineEvent[]>(`/incidents/${incidentId}/timeline`, { params }).then((r) => r.data),
  getFaultStatus: () => api.get<FaultInjectionStatus>('/fault-injection/status').then((r) => r.data),
  startFaultInjection: (payload: {
    target_service: string;
    fault_type: string;
    fault_intensity: number;
    duration_seconds: number;
    scenario_name: string;
  }) => api.post<FaultInjectionStatus>('/fault-injection/start', payload).then((r) => r.data),
  stopFaultInjection: () => api.post<FaultInjectionStatus>('/fault-injection/stop').then((r) => r.data),
  resetFaultInjection: () => api.post<FaultInjectionStatus>('/fault-injection/reset').then((r) => r.data),
  replayIncident: (payload: {
    scenario_name: string;
    service_latencies?: Record<string, number>;
    error_services?: string[];
    reset?: boolean;
  }) => api.post<ReplayResponse>('/incidents/replay', payload).then((r) => r.data),
  sendHelpChat: (message: string) =>
    api.post<{ reply: string; suggestions: string[] }>('/help/chat', { message }).then((r) => r.data),
  getTelemetryStatus: () => api.get('/telemetry/status').then((r) => r.data),
  getConnections: () => api.get('/connections').then((r) => r.data),
  createConnection: (payload: {
    connection_name: string;
    environment: string;
    connection_method: 'collector' | 'sdk';
    language?: string;
    framework?: string;
    target_service?: string;
  }) => api.post('/connections', payload).then((r) => r.data),
  verifyConnection: (connectionId: string) =>
    api.post(`/connections/${connectionId}/verify`).then((r) => r.data),
  revokeConnection: (connectionId: string) =>
    api.post(`/connections/${connectionId}/revoke`).then((r) => r.data),
  sendOtlpTraces: (payload: Record<string, unknown>, token: string) =>
    api
      .post('/otlp/v1/traces', payload, {
        headers: { Authorization: `Bearer ${token}` },
      })
      .then((r) => r.data),
};
