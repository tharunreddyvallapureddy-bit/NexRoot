import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  CheckCircle2,
  Database,
  RefreshCw,
  Server,
  ShieldAlert,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { nexrootApi } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { useLiveTelemetryStream } from '../hooks/useLiveTelemetryStream';
import type { OverviewResponse, ServiceMetricPoint } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

interface Props {
  searchQuery: string;
  onRefreshGlobal: () => void;
}

export const OverviewPage: React.FC<Props> = ({ searchQuery, onRefreshGlobal }) => {
  const navigate = useNavigate();
  const { isDemoWorkspace } = useAuth();
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [metrics, setMetrics] = useState<ServiceMetricPoint[]>([]);
  const [selectedService, setSelectedService] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [busyMsg, setBusyMsg] = useState<string | null>(null);

  const loadData = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const [ov, met] = await Promise.all([
        nexrootApi.getOverview(),
        nexrootApi.getMetrics(selectedService || undefined, 60),
      ]);
      setOverview(ov);
      setMetrics(met.metrics);
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const interval = window.setInterval(() => loadData(true), 10000);
    return () => window.clearInterval(interval);
  }, [selectedService]);

  useLiveTelemetryStream(() => {
    loadData(true);
    onRefreshGlobal();
  });

  const handleSeedSynthetic = async () => {
    setBusyMsg('Generating synthetic baseline telemetry...');
    try {
      await nexrootApi.generateSynthetic(12, false);
      await loadData();
      onRefreshGlobal();
    } finally {
      setBusyMsg(null);
    }
  };

  const filteredServices = (overview?.services || []).filter((s) =>
    s.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const chartData = metrics.map((m) => ({
    time: new Date(m.timestamp).toLocaleTimeString([], { hour12: false }),
    service: m.service_name,
    responseMs: Number(m.response_time_ms.toFixed(1)),
    localMs: Number(m.local_processing_ms.toFixed(1)),
    waitingMs: Number(m.waiting_time_ms.toFixed(1)),
    errorPct: Number((m.error_rate * 100).toFixed(2)),
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">System Overview</h1>
          <p className="text-sm text-slate-400">
            Real-time microservice health, local processing vs. downstream waiting breakdown
          </p>
        </div>
        <div className="flex items-center gap-3">
          {isDemoWorkspace ? (
            <button
              type="button"
              onClick={handleSeedSynthetic}
              disabled={!!busyMsg}
              className="flex items-center gap-2 rounded-lg border border-slate-700 bg-[#172033] px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-50"
            >
              <Database className="h-4 w-4 text-blue-400" />
              Seed Synthetic Baseline
            </button>
          ) : (
            <button
              type="button"
              onClick={() => navigate('/integrations')}
              className="flex items-center gap-2 rounded-lg border border-slate-700 bg-[#172033] px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
            >
              <Database className="h-4 w-4 text-blue-400" />
              Connect OpenTelemetry
            </button>
          )}
          <button
            type="button"
            onClick={() => loadData()}
            className="rounded-lg border border-slate-700 bg-[#172033] p-2 text-slate-300 hover:bg-slate-800"
            title="Refresh"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {busyMsg && (
        <div className="rounded-lg border border-blue-500/30 bg-blue-500/10 px-4 py-2.5 text-sm text-blue-300">
          {busyMsg}
        </div>
      )}

      {/* Summary Cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Services</span>
            <Server className="h-4 w-4 text-blue-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">{overview?.total_services ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Healthy</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-emerald-400">{overview?.healthy_services ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Degraded</span>
            <ShieldAlert className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-amber-400">{overview?.degraded_services ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Critical</span>
            <AlertOctagon className="h-4 w-4 text-red-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-red-400">{overview?.critical_services ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Active Incidents</span>
            <Activity className="h-4 w-4 text-red-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">{overview?.active_incidents ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Avg Response</span>
            <Activity className="h-4 w-4 text-blue-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">
            {overview ? `${overview.avg_response_time_ms.toFixed(1)} ms` : '0 ms'}
          </div>
        </div>
      </div>

      {/* Performance Charts */}
      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-white">System Performance Trends</h2>
            <p className="text-xs text-slate-400">Response time, local processing, waiting time, and error rate</p>
          </div>
          <select
            value={selectedService}
            onChange={(e) => setSelectedService(e.target.value)}
            className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-1.5 text-xs text-slate-200 focus:border-blue-500 focus:outline-none"
          >
            <option value="">All Services</option>
            {(overview?.services || []).map((s) => (
              <option key={s.name} value={s.name}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        {chartData.length === 0 ? (
          <div className="flex h-60 items-center justify-center text-sm text-slate-400">
            No telemetry recorded yet. Click "Seed Synthetic Baseline" or ingest OpenTelemetry spans.
          </div>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="time" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} unit="ms" />
                <Tooltip
                  contentStyle={{ backgroundColor: '#111827', borderColor: '#334155', color: '#F8FAFC' }}
                />
                <Legend />
                <Line type="monotone" dataKey="responseMs" name="Response (ms)" stroke="#3B82F6" strokeWidth={2} dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="localMs" name="Local Processing (ms)" stroke="#10B981" strokeWidth={2} dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="waitingMs" name="Waiting Time (ms)" stroke="#F59E0B" strokeWidth={2} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Service Health Table + Recent Incidents */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5 xl:col-span-2">
          <h2 className="mb-4 text-base font-semibold text-white">Service Health & Latency Split</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <th className="pb-3 pr-4">Service</th>
                  <th className="pb-3 pr-4">Status</th>
                  <th className="pb-3 pr-4 text-right">Response</th>
                  <th className="pb-3 pr-4 text-right">Local</th>
                  <th className="pb-3 pr-4 text-right">Waiting</th>
                  <th className="pb-3 text-right">Error Rate</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {filteredServices.map((svc) => (
                  <tr key={svc.name} className="hover:bg-slate-800/40">
                    <td className="py-3 pr-4 font-medium text-white">{svc.name}</td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={svc.health_status} />
                    </td>
                    <td className="py-3 pr-4 text-right text-slate-200">{svc.avg_response_time_ms.toFixed(1)} ms</td>
                    <td className="py-3 pr-4 text-right text-emerald-400">{svc.avg_local_processing_ms.toFixed(1)} ms</td>
                    <td className="py-3 pr-4 text-right text-amber-400">{svc.avg_waiting_time_ms.toFixed(1)} ms</td>
                    <td className="py-3 text-right text-slate-300">{(svc.error_rate * 100).toFixed(2)}%</td>
                  </tr>
                ))}
                {filteredServices.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-slate-400">
                      No services discovered yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <h2 className="mb-4 text-base font-semibold text-white">Recent Incidents</h2>
          <div className="space-y-3">
            {(overview?.recent_incidents || []).map((inc) => (
              <button
                key={inc.incident_id}
                type="button"
                onClick={() => navigate(`/root-cause?incident=${inc.incident_id}`)}
                className="w-full rounded-lg border border-slate-800 bg-[#0B1120]/70 p-3.5 text-left transition hover:border-blue-500/50"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-blue-400">{inc.incident_id}</span>
                  <StatusBadge status={inc.severity} />
                </div>
                <div className="mt-1.5 text-sm font-medium text-white">
                  Suspected: {inc.primary_root_cause || 'Inconclusive'}
                </div>
                <div className="mt-1 flex items-center justify-between text-xs text-slate-400">
                  <span>{inc.started_at.slice(0, 19).replace('T', ' ')}</span>
                  <StatusBadge status={inc.status} />
                </div>
              </button>
            ))}
            {(overview?.recent_incidents || []).length === 0 && (
              <div className="py-8 text-center text-sm text-slate-400">
                No incidents recorded. System operating normally.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
