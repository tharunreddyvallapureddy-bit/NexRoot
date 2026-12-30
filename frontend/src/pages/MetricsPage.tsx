import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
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
import { useLiveTelemetryStream } from '../hooks/useLiveTelemetryStream';
import type { BaselineSummary, ServiceMetricPoint } from '../types/api';

export const MetricsPage: React.FC = () => {
  const [selectedService, setSelectedService] = useState<string>('');
  const [metrics, setMetrics] = useState<ServiceMetricPoint[]>([]);
  const [baselines, setBaselines] = useState<BaselineSummary[]>([]);

  const loadMetrics = () => {
    nexrootApi.getMetrics(selectedService || undefined, 100).then((res) => {
      setMetrics(res.metrics);
      setBaselines(res.baselines);
    });
  };

  useEffect(() => {
    loadMetrics();
    const interval = window.setInterval(loadMetrics, 10000);
    return () => window.clearInterval(interval);
  }, [selectedService]);

  useLiveTelemetryStream(() => {
    loadMetrics();
  });

  const serviceOptions = Array.from(new Set(baselines.map((b) => b.service_name)));
  const chartData = metrics.map((m) => ({
    time: new Date(m.timestamp).toLocaleTimeString([], { hour12: false }),
    response: Number(m.response_time_ms.toFixed(1)),
    local: Number(m.local_processing_ms.toFixed(1)),
    waiting: Number(m.waiting_time_ms.toFixed(1)),
    errorPct: Number((m.error_rate * 100).toFixed(2)),
    cpu: m.cpu_usage,
    memory: m.memory_usage,
  }));

  const hasCpuMem = metrics.some((m) => m.cpu_usage !== null || m.memory_usage !== null);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Metrics & Monitoring</h1>
          <p className="text-sm text-slate-400">
            Historical baselines, local processing vs. waiting time, and error-rate trends
          </p>
        </div>
        <select
          value={selectedService}
          onChange={(e) => setSelectedService(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#172033] px-3 py-2 text-xs text-white"
        >
          <option value="">All Services</option>
          {serviceOptions.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Local Processing vs. Downstream Waiting (ms)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData.slice(-20)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="time" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#334155' }} />
                <Legend />
                <Bar dataKey="local" name="Local (ms)" stackId="a" fill="#10B981" isAnimationActive={false} />
                <Bar dataKey="waiting" name="Waiting (ms)" stackId="a" fill="#F59E0B" isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Error Rate Trend (%)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData.slice(-30)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="time" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#334155' }} />
                <Line type="monotone" dataKey="errorPct" name="Error Rate %" stroke="#EF4444" strokeWidth={2} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {hasCpuMem ? (
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Observed CPU & Memory Utilization (%)</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData.filter((d) => d.cpu !== null || d.memory !== null)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="time" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} domain={[0, 100]} />
                <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#334155' }} />
                <Legend />
                <Line type="monotone" dataKey="cpu" name="CPU %" stroke="#3B82F6" />
                <Line type="monotone" dataKey="memory" name="Memory %" stroke="#A855F7" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-4 text-xs text-slate-400">
          CPU and Memory utilization telemetry has not been reported by current spans (NexRoot never fabricates unavailable resource metrics).
        </div>
      )}

      {/* Historical Baselines Table */}
      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Historical Performance Baselines</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="pb-2 pr-4">Service</th>
                <th className="pb-2 pr-4 text-right">Samples</th>
                <th className="pb-2 pr-4 text-right">Mean Local</th>
                <th className="pb-2 pr-4 text-right">Std Dev</th>
                <th className="pb-2 pr-4 text-right">Median</th>
                <th className="pb-2 pr-4 text-right">P95 Local</th>
                <th className="pb-2 text-right">P99 Local</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {baselines.map((b) => (
                <tr key={b.service_name}>
                  <td className="py-2.5 pr-4 font-semibold text-white">{b.service_name}</td>
                  <td className="py-2.5 pr-4 text-right text-slate-300">{b.sample_count}</td>
                  <td className="py-2.5 pr-4 text-right text-emerald-400">{b.mean_local_ms.toFixed(1)} ms</td>
                  <td className="py-2.5 pr-4 text-right text-slate-300">{b.std_local_ms.toFixed(1)} ms</td>
                  <td className="py-2.5 pr-4 text-right text-slate-300">{b.median_local_ms.toFixed(1)} ms</td>
                  <td className="py-2.5 pr-4 text-right text-amber-400">{b.p95_local_ms.toFixed(1)} ms</td>
                  <td className="py-2.5 text-right text-red-400">{b.p99_local_ms.toFixed(1)} ms</td>
                </tr>
              ))}
              {baselines.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-slate-400">
                    No baselines computed yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
