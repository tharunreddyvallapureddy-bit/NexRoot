export interface ServiceOut {
  name: string;
  display_name: string;
  environment: string;
  health_status: 'healthy' | 'degraded' | 'critical' | string;
  anomaly_status: string;
  avg_response_time_ms: number;
  avg_local_processing_ms: number;
  avg_waiting_time_ms: number;
  error_rate: number;
  cpu_usage: number | null;
  memory_usage: number | null;
  last_seen_at: string | null;
  upstream_services: string[];
  downstream_services: string[];
}

export interface OverviewIncidentItem {
  incident_id: string;
  title: string;
  severity: string;
  status: string;
  started_at: string;
  primary_root_cause: string | null;
  affected_services: string[];
}

export interface OverviewResponse {
  total_services: number;
  healthy_services: number;
  degraded_services: number;
  critical_services: number;
  active_incidents: number;
  avg_response_time_ms: number;
  services: ServiceOut[];
  recent_incidents: OverviewIncidentItem[];
}

export interface TopologyNode {
  id: string;
  service_name: string;
  display_name: string;
  health_status: string;
  anomaly_status: string;
  response_time_ms: number;
  local_processing_ms: number;
  waiting_time_ms: number;
  error_rate: number;
  cpu_usage: number | null;
  memory_usage: number | null;
  is_root_cause: boolean;
  is_affected: boolean;
  upstream_services: string[];
  downstream_services: string[];
  position: { x: number; y: number };
}

export interface TopologyEdge {
  id: string;
  source: string;
  target: string;
  call_count: number;
  error_count: number;
  avg_latency_ms: number;
  is_affected_path: boolean;
}

export interface TopologyResponse {
  nodes: TopologyNode[];
  edges: TopologyEdge[];
  root_cause_service: string | null;
  affected_services: string[];
}

export interface RootCauseCandidate {
  rank: number;
  service_name: string;
  total_score: number;
  local_anomaly_score: number;
  temporal_precedence_score: number;
  dependency_evidence_score: number;
  waiting_propagation_score: number;
  error_correlation_score: number;
  trace_completeness_factor: number;
  current_local_ms: number;
  baseline_local_ms: number;
  current_waiting_ms: number;
  error_onset_at: string | null;
  evidence: string[];
  summary_text: string;
}

export interface IncidentOut {
  incident_id: string;
  title: string;
  severity: string;
  status: string;
  started_at: string;
  resolved_at: string | null;
  affected_services: string[];
  primary_root_cause: string | null;
  top_three_candidates: string[];
  overall_latency_increase_pct: number;
  error_count: number;
  trace_completeness_score: number;
  is_inconclusive: boolean;
  telemetry_source: string;
}

export interface IncidentAnalysisOut {
  incident: IncidentOut;
  candidates: RootCauseCandidate[];
  investigation_summary: string;
  incomplete_trace_warnings: string[];
}

export interface TimelineEvent {
  id: number;
  incident_id: string | null;
  service_name: string;
  event_type: string;
  timestamp: string;
  observed_value: number;
  baseline_value: number;
  z_score: number;
  severity: string;
  is_earliest: boolean;
  details: Record<string, unknown>;
}

export interface SpanOut {
  span_id: string;
  trace_id: string;
  parent_span_id: string | null;
  service_name: string;
  operation_name: string;
  start_time_ns: number;
  end_time_ns: number;
  duration_ms: number;
  local_processing_ms: number;
  waiting_time_ms: number;
  inferred_waiting_ms: number;
  status: string;
  error_message: string | null;
  attributes: Record<string, unknown>;
  telemetry_source: string;
}

export interface TraceSummary {
  trace_id: string;
  root_service: string | null;
  root_operation: string | null;
  start_time_ns: number;
  end_time_ns: number;
  duration_ms: number;
  span_count: number;
  error_count: number;
  status: string;
  is_complete: boolean;
  completeness_score: number;
  missing_span_notes: string | null;
  telemetry_source: string;
  created_at: string;
}

export interface TraceDetail extends TraceSummary {
  spans: SpanOut[];
}

export interface ServiceMetricPoint {
  service_name: string;
  timestamp: string;
  response_time_ms: number;
  local_processing_ms: number;
  waiting_time_ms: number;
  error_rate: number;
  request_count: number;
  cpu_usage: number | null;
  memory_usage: number | null;
  telemetry_source: string;
}

export interface BaselineSummary {
  service_name: string;
  sample_count: number;
  mean_local_ms: number;
  std_local_ms: number;
  median_local_ms: number;
  p95_local_ms: number;
  p99_local_ms: number;
  mean_response_ms: number;
  std_response_ms: number;
  mean_waiting_ms: number;
  mean_error_rate: number;
}

export interface MetricsResponse {
  metrics: ServiceMetricPoint[];
  baselines: BaselineSummary[];
}

export interface FaultScenario {
  scenario_id: string;
  scenario_name: string;
  target_service: string;
  fault_type: string;
  fault_intensity: number;
  duration_seconds: number;
  status: string;
  started_at: string;
  stopped_at: string | null;
  detected_root_cause: string | null;
  detection_matched: boolean | null;
}

export interface FaultInjectionStatus {
  active_scenario: FaultScenario | null;
  recent_scenarios: FaultScenario[];
  latest_analysis: IncidentAnalysisOut | null;
}

export interface ReplayResponse {
  scenario_name: string;
  analysis: IncidentAnalysisOut | null;
  message: string;
}
