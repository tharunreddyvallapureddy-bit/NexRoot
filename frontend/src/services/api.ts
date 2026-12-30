import axios from 'axios';
import { firebaseAuth } from '../lib/firebase';
import type { SessionData } from '../contexts/AuthContext';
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

let activeOrgIdHeader: string | null = null;

export function setApiAuthContext(orgId: string | null) {
  activeOrgIdHeader = orgId;
}

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 15000,
});

api.interceptors.request.use(async (config) => {
  const user = firebaseAuth.currentUser;
  if (user) {
    const token = await user.getIdToken();
    config.headers.Authorization = `Bearer ${token}`;
  }
  if (activeOrgIdHeader) {
    config.headers['X-Organization-Id'] = activeOrgIdHeader;
  }
  return config;
});

export const nexrootApi = {
  syncAuthSession: () => api.post<SessionData>('/auth/session').then((r) => r.data),
  registerOrganization: (payload: Record<string, unknown>) =>
    api.post('/organizations/register', payload).then((r) => r.data),
  completeOnboarding: () => api.post('/organizations/onboarding/complete').then((r) => r.data),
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
    api
      .post<{
        reply: string;
        suggestions: string[];
        corpus_size: number;
        learned_questions: number;
        confidence: number;
      }>('/help/chat', { message })
      .then((r) => r.data),
  sendHelpFeedback: (question: string, answer: string) =>
    api.post('/help/feedback', { question, answer }).then((r) => r.data),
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
  getTeamMembers: () => api.get('/team/members').then((r) => r.data),
  getTeamInvitations: () => api.get('/team/invitations').then((r) => r.data),
  createTeamInvitation: (payload: { email: string; role: string; assigned_service_ids: string[] }) =>
    api.post('/team/invitations', payload).then((r) => r.data),
  revokeTeamInvitation: (inviteId: string) =>
    api.post(`/team/invitations/${inviteId}/revoke`).then((r) => r.data),
  acceptTeamInvitation: (organization_id: string, token: string) =>
    api.post('/team/accept-invite', { organization_id, token }).then((r) => r.data),
  updateTeamMember: (uid: string, payload: { role?: string; assigned_service_ids?: string[] }) =>
    api.patch(`/team/members/${uid}`, payload).then((r) => r.data),
  removeTeamMember: (uid: string) => api.delete(`/team/members/${uid}`).then((r) => r.data),
  getAuditLogs: () => api.get('/audit-logs').then((r) => r.data),
  getSubscription: () => api.get('/subscription').then((r) => r.data),
  checkoutSubscriptionPlan: (payload: {
    plan: string;
    payment_method: 'upi' | 'card' | 'netbanking';
    payer_name: string;
    payment_reference: string;
  }) => api.post('/subscription/checkout', payload).then((r) => r.data),
  updateSubscriptionPlan: (plan: string) =>
    api.post('/subscription/plan', null, { params: { plan } }).then((r) => r.data),
};
