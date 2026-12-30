import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Background,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  ArrowRight,
  Check,
  Code2,
  Copy,
  Network,
  Play,
  RefreshCw,
  Server,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { nexrootApi } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { IS_DEMO_MODE } from '../lib/firebase';
import type { TopologyResponse } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

interface ConnectionItem {
  connection_id: string;
  connection_name: string;
  environment: string;
  connection_method: string;
  language?: string;
  framework?: string;
  target_service?: string;
  token_prefix: string;
  status: string;
  services_discovered: number;
  dependencies_discovered: number;
  traces_received: number;
  spans_received: number;
  last_telemetry_at: string | null;
  created_at: string;
}

interface TelemetryStatus {
  connection_status: string;
  active_connections: number;
  discovered_services: number;
  discovered_dependencies: number;
  total_traces_received: number;
  last_telemetry_received: string | null;
}

interface CreatedCreds {
  connection: ConnectionItem;
  ingestion_token: string;
  otlp_http_endpoint: string;
  otlp_grpc_endpoint: string;
}

interface VerifyResult {
  connection_id: string;
  status: string;
  verification_state: string;
  message: string;
  services_discovered: number;
  dependencies_discovered: number;
  traces_received: number;
  spans_received: number;
  detected_services: string[];
}

export const ConnectInfrastructurePage: React.FC = () => {
  const navigate = useNavigate();
  const { activeWorkspace } = useAuth();
  const needsSubscription = !IS_DEMO_MODE && activeWorkspace?.subscription_status !== 'active';

  const [status, setStatus] = useState<TelemetryStatus | null>(null);
  const [connections, setConnections] = useState<ConnectionItem[]>([]);
  const [topology, setTopology] = useState<TopologyResponse | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  // Active wizard: null | 'collector' | 'sdk'
  const [wizardMode, setWizardMode] = useState<'collector' | 'sdk' | null>(null);
  const [wizardStep, setWizardStep] = useState(1);

  // Form inputs
  const [connName, setConnName] = useState('prod-otel-collector');
  const [envName, setEnvName] = useState('production');
  const [sdkLang, setSdkLang] = useState<'python' | 'java' | 'nodejs' | 'go'>('python');
  const [sdkService, setSdkService] = useState('order-service');
  const [sdkFramework, setSdkFramework] = useState('fastapi');

  const [createdCreds, setCreatedCreds] = useState<CreatedCreds | null>(null);
  const [verifyRes, setVerifyRes] = useState<VerifyResult | null>(null);
  const [busy, setBusy] = useState(false);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  const copyText = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    showToast(`Copied ${label} to clipboard`);
  };

  const loadAll = async () => {
    const [st, conns, topo] = await Promise.all([
      nexrootApi.getTelemetryStatus(),
      nexrootApi.getConnections(),
      nexrootApi.getTopology(),
    ]);
    setStatus(st);
    setConnections(conns);
    setTopology(topo);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const openWizard = (mode: 'collector' | 'sdk') => {
    setWizardMode(mode);
    setWizardStep(1);
    setCreatedCreds(null);
    setVerifyRes(null);
    setConnName(mode === 'collector' ? 'otel-collector-prod' : `${sdkService}-sdk`);
  };

  const handleGenerateCredentials = async () => {
    setBusy(true);
    try {
      const res: CreatedCreds = await nexrootApi.createConnection({
        connection_name: wizardMode === 'sdk' ? `${sdkService}-${envName}` : connName,
        environment: envName,
        connection_method: wizardMode || 'collector',
        language: wizardMode === 'sdk' ? sdkLang : undefined,
        framework: wizardMode === 'sdk' ? sdkFramework : undefined,
        target_service: wizardMode === 'sdk' ? sdkService : undefined,
      });
      setCreatedCreds(res);
      setWizardStep(2);
      await loadAll();
      showToast('Connection credentials generated (token shown once)');
    } finally {
      setBusy(false);
    }
  };

  const handleVerify = async (connId: string) => {
    setBusy(true);
    try {
      const res: VerifyResult = await nexrootApi.verifyConnection(connId);
      setVerifyRes(res);
      await loadAll();
      showToast(res.message);
    } finally {
      setBusy(false);
    }
  };

  const handleRevoke = async (connId: string) => {
    await nexrootApi.revokeConnection(connId);
    await loadAll();
    showToast(`Revoked credentials for ${connId}`);
  };

  const handleSendSampleOtlpTrace = async () => {
    if (!createdCreds) return;
    setBusy(true);
    try {
      const nowNs = Date.now() * 1_000_000;
      const ms = 1_000_000;
      const traceId = `otlp${Date.now().toString(16)}`;
      const payload = {
        resourceSpans: [
          {
            resource: { attributes: [{ key: 'service.name', value: { stringValue: 'order-service' } }] },
            scopeSpans: [
              {
                spans: [
                  {
                    traceId,
                    spanId: `${traceId}-ord`,
                    name: 'POST /orders',
                    startTimeUnixNano: nowNs,
                    endTimeUnixNano: nowNs + 220 * ms,
                    status: { code: 1 },
                  },
                ],
              },
            ],
          },
          {
            resource: { attributes: [{ key: 'service.name', value: { stringValue: 'payment-service' } }] },
            scopeSpans: [
              {
                spans: [
                  {
                    traceId,
                    spanId: `${traceId}-pay`,
                    parentSpanId: `${traceId}-ord`,
                    name: 'ChargeCard',
                    startTimeUnixNano: nowNs + 30 * ms,
                    endTimeUnixNano: nowNs + 190 * ms,
                    status: { code: 1 },
                  },
                ],
              },
            ],
          },
          {
            resource: { attributes: [{ key: 'service.name', value: { stringValue: 'database-service' } }] },
            scopeSpans: [
              {
                spans: [
                  {
                    traceId,
                    spanId: `${traceId}-db`,
                    parentSpanId: `${traceId}-pay`,
                    name: 'INSERT payments',
                    startTimeUnixNano: nowNs + 50 * ms,
                    endTimeUnixNano: nowNs + 170 * ms,
                    status: { code: 1 },
                  },
                ],
              },
            ],
          },
        ],
      };
      await nexrootApi.sendOtlpTraces(payload, createdCreds.ingestion_token);
      await handleVerify(createdCreds.connection.connection_id);
    } finally {
      setBusy(false);
    }
  };

  const collectorYaml = createdCreds
    ? `exporters:
  otlphttp/nexroot:
    endpoint: "${createdCreds.otlp_http_endpoint.replace('/v1/traces', '')}"
    headers:
      authorization: "Bearer ${createdCreds.ingestion_token}"

service:
  pipelines:
    traces:
      receivers: [otlp]   # Preserve your existing receivers
      processors: [batch] # Preserve your existing processors
      exporters: [otlphttp/nexroot]`
    : '';

  const pythonInstallCmd = `pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp opentelemetry-instrumentation-fastapi opentelemetry-instrumentation-requests`;

  const pythonCode = `import os
from fastapi import FastAPI
import requests
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor

resource = Resource.create({"service.name": os.getenv("OTEL_SERVICE_NAME", "${sdkService}")})
provider = TracerProvider(resource=resource)
exporter = OTLPSpanExporter(
    endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"),
    headers={"authorization": os.getenv("OTEL_EXPORTER_OTLP_AUTH_HEADER", "")},
)
provider.add_span_processor(BatchSpanProcessor(exporter))
trace.set_tracer_provider(provider)

app = FastAPI()
FastAPIInstrumentor.instrument_app(app)
RequestsInstrumentor().instrument()`;

  const envVarsSnippet = createdCreds
    ? `OTEL_SERVICE_NAME=${sdkService}
OTEL_EXPORTER_OTLP_ENDPOINT=${createdCreds.otlp_http_endpoint}
OTEL_EXPORTER_OTLP_HEADERS=authorization=Bearer_${createdCreds.ingestion_token}
OTEL_EXPORTER_OTLP_AUTH_HEADER="Bearer ${createdCreds.ingestion_token}"`
    : '';

  const flowNodes: Node[] = (topology?.nodes || []).map((n) => ({
    id: n.id,
    position: n.position,
    data: { label: `${n.service_name} (${n.response_time_ms.toFixed(0)} ms)` },
    style: {
      background: '#172033',
      color: '#F8FAFC',
      border: `1.5px solid ${
        n.health_status === 'critical' ? '#EF4444' : n.health_status === 'degraded' ? '#F59E0B' : '#10B981'
      }`,
      borderRadius: '10px',
      fontSize: '12px',
      padding: '8px 12px',
    },
  }));

  const flowEdges: Edge[] = (topology?.edges || []).map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    label: `${e.call_count} calls`,
    style: { stroke: '#3B82F6' },
    markerEnd: { type: MarkerType.ArrowClosed, color: '#3B82F6' },
  }));

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed right-6 top-20 z-50 flex items-center gap-2 rounded-lg border border-blue-500/40 bg-[#111827] px-4 py-2.5 text-sm text-blue-200 shadow-2xl">
          <Check className="h-4 w-4 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Connect Your Infrastructure</h1>
          <p className="text-sm text-slate-400">
            Connect your microservices to NexRoot and automatically discover service dependencies through distributed tracing.
          </p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          className="flex items-center gap-2 rounded-lg border border-slate-700 bg-[#172033] px-3 py-2 text-xs text-slate-200 hover:bg-slate-800"
        >
          <RefreshCw className="h-4 w-4" />
          Refresh Status
        </button>
      </div>

      {/* Telemetry Flow Diagram */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-[#172033] px-5 py-3 text-xs text-slate-300">
        {[
          'App / OTel Collector',
          'Authenticated OTLP/HTTP',
          'Span Validation & Timing',
          'Service & Dependency Discovery',
          'NetworkX Graph',
          'Root-Cause Engine',
        ].map((step, i, arr) => (
          <React.Fragment key={step}>
            <span className="rounded-md bg-[#0B1120] px-2.5 py-1 font-medium text-blue-300">{step}</span>
            {i < arr.length - 1 && <ArrowRight className="h-3.5 w-3.5 text-slate-500" />}
          </React.Fragment>
        ))}
      </div>

      {needsSubscription && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-amber-500/40 bg-amber-500/10 p-5">
          <div>
            <h2 className="text-base font-bold text-amber-300">Subscription Required to Connect Live Services</h2>
            <p className="mt-1 text-xs text-amber-200">
              You can explore the NexRoot website and features freely, but connecting OpenTelemetry services and ingesting live telemetry requires an active plan.
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate('/subscription')}
            className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500"
          >
            Buy Subscription Plan
          </button>
        </div>
      )}

      {/* Status KPIs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="text-xs text-slate-400">Connection Status</div>
          <div className="mt-2">
            <StatusBadge status={status?.connection_status || 'disconnected'} />
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="text-xs text-slate-400">Discovered Services</div>
          <div className="mt-2 text-2xl font-bold text-white">{status?.discovered_services ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="text-xs text-slate-400">Dependencies</div>
          <div className="mt-2 text-2xl font-bold text-blue-400">{status?.discovered_dependencies ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="text-xs text-slate-400">Total Traces Received</div>
          <div className="mt-2 text-2xl font-bold text-emerald-400">{status?.total_traces_received ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="text-xs text-slate-400">Last Telemetry Received</div>
          <div className="mt-2 text-xs font-medium text-slate-200">
            {status?.last_telemetry_received
              ? status.last_telemetry_received.slice(0, 19).replace('T', ' ')
              : 'Waiting...'}
          </div>
        </div>
      </div>

      {/* Two Connection Method Cards */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="flex flex-col justify-between rounded-xl border border-slate-800 bg-[#172033] p-6">
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-600/20 text-blue-400">
                <Server className="h-5 w-5" />
              </div>
              <h2 className="text-lg font-bold text-white">Connect Existing OpenTelemetry Collector</h2>
            </div>
            <p className="mt-3 text-sm text-slate-300">
              For organizations already using OpenTelemetry, connect your existing Collector to NexRoot by configuring NexRoot as an additional telemetry exporter.
            </p>
            <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-slate-400">
              <li>Zero application code changes required</li>
              <li>Preserves your existing receivers, processors, and pipelines</li>
              <li>Authenticated OTLP ingestion with automatic dependency discovery</li>
            </ul>
          </div>
          <button
            type="button"
            disabled={needsSubscription}
            onClick={() => openWizard('collector')}
            className="mt-6 w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
          >
            {needsSubscription ? 'Subscription Required' : 'Configure Collector'}
          </button>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-slate-800 bg-[#172033] p-6">
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-600/20 text-emerald-400">
                <Code2 className="h-5 w-5" />
              </div>
              <h2 className="text-lg font-bold text-white">Instrument Application and Connect to NexRoot</h2>
            </div>
            <p className="mt-3 text-sm text-slate-300">
              For applications not yet instrumented with OpenTelemetry, install the required instrumentation and export traces to NexRoot.
            </p>
            <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-slate-400">
              <li>Full Python FastAPI + Requests instrumentation wizard</li>
              <li>Environment-variable-driven secrets (no hardcoded tokens)</li>
              <li>Setup guides for Java, Node.js, and Go</li>
            </ul>
          </div>
          <button
            type="button"
            disabled={needsSubscription}
            onClick={() => openWizard('sdk')}
            className="mt-6 w-full rounded-lg border border-blue-500/40 bg-blue-600/15 px-4 py-2.5 text-sm font-semibold text-blue-300 hover:bg-blue-600/25 disabled:opacity-50"
          >
            {needsSubscription ? 'Subscription Required' : 'Instrument Application'}
          </button>
        </div>
      </div>

      {/* Multi-step Setup Wizard */}
      {wizardMode && (
        <div className="rounded-xl border border-blue-500/40 bg-[#172033] p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <h3 className="text-base font-bold text-white">
              {wizardMode === 'collector'
                ? 'OpenTelemetry Collector Setup Wizard'
                : 'Application Instrumentation Wizard'}
            </h3>
            <div className="flex gap-2 text-xs">
              {(wizardMode === 'collector' ? [1, 2, 3, 4] : [1, 2, 3, 4, 5]).map((s) => (
                <button
                  key={s}
                  type="button"
                  disabled={s > 1 && !createdCreds}
                  onClick={() => setWizardStep(s)}
                  className={`rounded-md px-2.5 py-1 font-medium ${
                    wizardStep === s
                      ? 'bg-blue-600 text-white'
                      : 'bg-[#0B1120] text-slate-400 disabled:opacity-40'
                  }`}
                >
                  Step {s}
                </button>
              ))}
            </div>
          </div>

          {wizardStep === 1 && (
            <div className="space-y-4">
              {wizardMode === 'sdk' && (
                <div>
                  <label className="text-xs font-medium text-slate-300">Programming Language</label>
                  <div className="mt-1.5 flex flex-wrap gap-2">
                    {(['python', 'java', 'nodejs', 'go'] as const).map((lang) => (
                      <button
                        key={lang}
                        type="button"
                        onClick={() => setSdkLang(lang)}
                        className={`rounded-lg px-3 py-1.5 text-xs font-semibold uppercase ${
                          sdkLang === lang
                            ? 'bg-blue-600 text-white'
                            : 'border border-slate-700 bg-[#0B1120] text-slate-300'
                        }`}
                      >
                        {lang} {lang === 'python' ? '(Full Support)' : '(Guide)'}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div>
                  <label className="text-xs text-slate-300">
                    {wizardMode === 'sdk' ? 'Service Name' : 'Connection Name'}
                  </label>
                  <input
                    type="text"
                    value={wizardMode === 'sdk' ? sdkService : connName}
                    onChange={(e) =>
                      wizardMode === 'sdk' ? setSdkService(e.target.value) : setConnName(e.target.value)
                    }
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                  />
                </div>
                <div>
                  <label className="text-xs text-slate-300">Environment</label>
                  <select
                    value={envName}
                    onChange={(e) => setEnvName(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                  >
                    <option value="production">Production</option>
                  </select>
                </div>
                {wizardMode === 'sdk' && (
                  <div>
                    <label className="text-xs text-slate-300">Framework</label>
                    <input
                      type="text"
                      value={sdkFramework}
                      onChange={(e) => setSdkFramework(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                    />
                  </div>
                )}
              </div>

              <button
                type="button"
                disabled={busy}
                onClick={handleGenerateCredentials}
                className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500"
              >
                {busy ? 'Generating...' : 'Generate Connection Credentials'}
              </button>
            </div>
          )}

          {wizardStep === 2 && createdCreds && wizardMode === 'collector' && (
            <div className="space-y-4 text-xs">
              <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-amber-200">
                Save your ingestion token now — NexRoot stores only its SHA-256 hash and will not display it again.
              </div>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded-lg bg-[#0B1120] p-3">
                  <div className="text-slate-400">OTLP HTTP Endpoint</div>
                  <div className="mt-1 flex items-center justify-between gap-2 font-mono text-white">
                    <span className="truncate">{createdCreds.otlp_http_endpoint}</span>
                    <button type="button" onClick={() => copyText(createdCreds.otlp_http_endpoint, 'OTLP HTTP Endpoint')}>
                      <Copy className="h-4 w-4 text-blue-400" />
                    </button>
                  </div>
                </div>
                <div className="rounded-lg bg-[#0B1120] p-3">
                  <div className="text-slate-400">OTLP gRPC Endpoint</div>
                  <div className="mt-1 flex items-center justify-between gap-2 font-mono text-white">
                    <span className="truncate">{createdCreds.otlp_grpc_endpoint}</span>
                    <button type="button" onClick={() => copyText(createdCreds.otlp_grpc_endpoint, 'OTLP gRPC Endpoint')}>
                      <Copy className="h-4 w-4 text-blue-400" />
                    </button>
                  </div>
                </div>
              </div>
              <div className="rounded-lg bg-[#0B1120] p-3">
                <div className="text-slate-400">Bearer Token ({createdCreds.connection.environment})</div>
                <div className="mt-1 flex items-center justify-between gap-2 font-mono text-emerald-400">
                  <span className="truncate">{createdCreds.ingestion_token}</span>
                  <button type="button" onClick={() => copyText(createdCreds.ingestion_token, 'Ingestion Token')}>
                    <Copy className="h-4 w-4 text-blue-400" />
                  </button>
                </div>
              </div>
              <button type="button" onClick={() => setWizardStep(3)} className="rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white">
                Next: Collector Configuration
              </button>
            </div>
          )}

          {wizardStep === 2 && createdCreds && wizardMode === 'sdk' && (
            <div className="space-y-4 text-xs">
              {sdkLang !== 'python' ? (
                <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-amber-200">
                  {sdkLang.toUpperCase()} setup guide: install the official OpenTelemetry {sdkLang.toUpperCase()} SDK + OTLP/HTTP exporter and set the environment variables in Step 4. Full automated framework example is provided for Python FastAPI.
                </div>
              ) : (
                <div className="rounded-lg bg-[#0B1120] p-3">
                  <div className="mb-1 flex items-center justify-between text-slate-400">
                    <span>Python FastAPI Installation Commands</span>
                    <button type="button" onClick={() => copyText(pythonInstallCmd, 'pip install commands')}>
                      <Copy className="h-4 w-4 text-blue-400" />
                    </button>
                  </div>
                  <pre className="overflow-x-auto font-mono text-emerald-300">{pythonInstallCmd}</pre>
                </div>
              )}
              <button type="button" onClick={() => setWizardStep(3)} className="rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white">
                Next: Instrumentation Code
              </button>
            </div>
          )}

          {wizardStep === 3 && createdCreds && (
            <div className="space-y-4 text-xs">
              <div className="rounded-lg bg-[#0B1120] p-3">
                <div className="mb-1 flex items-center justify-between text-slate-400">
                  <span>
                    {wizardMode === 'collector'
                      ? 'Merge this exporter into your existing OpenTelemetry Collector config (preserve receivers & processors):'
                      : 'Python FastAPI + Requests OpenTelemetry Instrumentation:'}
                  </span>
                  <button
                    type="button"
                    onClick={() => copyText(wizardMode === 'collector' ? collectorYaml : pythonCode, 'Configuration')}
                  >
                    <Copy className="h-4 w-4 text-blue-400" />
                  </button>
                </div>
                <pre className="max-h-72 overflow-auto font-mono text-blue-300">
                  {wizardMode === 'collector' ? collectorYaml : pythonCode}
                </pre>
              </div>
              <button type="button" onClick={() => setWizardStep(4)} className="rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white">
                Next: {wizardMode === 'collector' ? 'Verify Connection' : 'Environment Variables'}
              </button>
            </div>
          )}

          {wizardStep === 4 && createdCreds && wizardMode === 'sdk' && (
            <div className="space-y-4 text-xs">
              <div className="rounded-lg bg-[#0B1120] p-3">
                <div className="mb-1 flex items-center justify-between text-slate-400">
                  <span>Environment Variables (.env)</span>
                  <button type="button" onClick={() => copyText(envVarsSnippet, 'Environment Variables')}>
                    <Copy className="h-4 w-4 text-blue-400" />
                  </button>
                </div>
                <pre className="overflow-x-auto font-mono text-emerald-300">{envVarsSnippet}</pre>
              </div>
              <button type="button" onClick={() => setWizardStep(5)} className="rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white">
                Next: Verify Instrumentation
              </button>
            </div>
          )}

          {((wizardStep === 4 && wizardMode === 'collector') || (wizardStep === 5 && wizardMode === 'sdk')) &&
            createdCreds && (
              <div className="space-y-4 text-xs">
                {wizardMode === 'sdk' && (
                  <div className="rounded-lg border border-slate-700 bg-[#0B1120] p-3 text-slate-300">
                    Note: Outgoing HTTP and database client calls must also be instrumented (e.g. `RequestsInstrumentor`, `SQLAlchemyInstrumentor`) so NexRoot can discover downstream dependencies.
                  </div>
                )}

                <div className="flex flex-wrap gap-3">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleVerify(createdCreds.connection.connection_id)}
                    className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white hover:bg-blue-500"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Verify Connection
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleSendSampleOtlpTrace}
                    className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-600/15 px-4 py-2 font-semibold text-emerald-300 hover:bg-emerald-600/25"
                  >
                    <Play className="h-3.5 w-3.5" />
                    Send Live OTLP Demo Trace
                  </button>
                </div>

                {verifyRes && (
                  <div className="rounded-lg border border-slate-700 bg-[#0B1120] p-4">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-white">{verifyRes.message}</span>
                      <StatusBadge status={verifyRes.status} />
                    </div>
                    <div className="mt-2 text-slate-400">
                      State: <span className="font-mono text-blue-300">{verifyRes.verification_state}</span> | Spans:{' '}
                      {verifyRes.spans_received} | Discovered Services:{' '}
                      {verifyRes.detected_services.join(', ') || 'None yet'}
                    </div>
                  </div>
                )}
              </div>
            )}
        </div>
      )}

      {/* Connection Monitoring Table */}
      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <h2 className="mb-3 text-base font-semibold text-white">Connection Monitoring</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="pb-2.5 pr-4">Connection ID</th>
                <th className="pb-2.5 pr-4">Name</th>
                <th className="pb-2.5 pr-4">Environment</th>
                <th className="pb-2.5 pr-4">Method</th>
                <th className="pb-2.5 pr-4">Status</th>
                <th className="pb-2.5 pr-4 text-right">Services</th>
                <th className="pb-2.5 pr-4">Last Telemetry</th>
                <th className="pb-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {connections.map((c) => (
                <tr key={c.connection_id}>
                  <td className="py-2.5 pr-4 font-mono text-blue-400">{c.connection_id}</td>
                  <td className="py-2.5 pr-4 font-semibold text-white">{c.connection_name}</td>
                  <td className="py-2.5 pr-4 capitalize text-slate-300">{c.environment}</td>
                  <td className="py-2.5 pr-4 uppercase text-slate-400">{c.connection_method}</td>
                  <td className="py-2.5 pr-4"><StatusBadge status={c.status} /></td>
                  <td className="py-2.5 pr-4 text-right text-slate-200">{c.services_discovered}</td>
                  <td className="py-2.5 pr-4 text-slate-400">
                    {c.last_telemetry_at ? c.last_telemetry_at.slice(0, 19).replace('T', ' ') : 'Never'}
                  </td>
                  <td className="py-2.5 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleVerify(c.connection_id)}
                        className="rounded border border-slate-700 bg-[#0B1120] px-2 py-1 text-[11px] text-blue-300 hover:bg-slate-800"
                      >
                        Recheck
                      </button>
                      {c.status !== 'revoked' && (
                        <button
                          type="button"
                          onClick={() => handleRevoke(c.connection_id)}
                          className="rounded border border-red-500/30 bg-red-500/10 px-2 py-1 text-[11px] text-red-400 hover:bg-red-500/20"
                        >
                          <Trash2 className="inline h-3 w-3" /> Revoke
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {connections.length === 0 && (
                <tr>
                  <td colSpan={8} className="py-6 text-center text-slate-400">
                    No connections configured yet. Choose a connection method above to begin.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Live Discovered Infrastructure Topology Preview */}
      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <div className="mb-3 flex items-center gap-2">
          <Network className="h-5 w-5 text-blue-400" />
          <h2 className="text-base font-semibold text-white">Discovered Infrastructure Graph (Live React Flow)</h2>
        </div>
        <div className="h-72 overflow-hidden rounded-lg border border-slate-800 bg-[#0B1120]">
          {flowNodes.length === 0 ? (
            <div className="flex h-full items-center justify-center gap-2 text-xs text-slate-400">
              <ShieldAlert className="h-4 w-4 text-slate-500" />
              No dependencies observed yet. Connect an application or send an OTLP trace to discover topology automatically.
            </div>
          ) : (
            <ReactFlow nodes={flowNodes} edges={flowEdges} fitView>
              <Background color="#1E293B" gap={18} />
            </ReactFlow>
          )}
        </div>
      </div>
    </div>
  );
};
