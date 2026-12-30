import React, { useEffect, useState } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { nexrootApi } from '../services/api';
import { useLiveTelemetryStream } from '../hooks/useLiveTelemetryStream';
import type { TraceDetail, TraceSummary } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const TracesPage: React.FC<{ searchQuery: string }> = ({ searchQuery }) => {
  const [traces, setTraces] = useState<TraceSummary[]>([]);
  const [selectedTrace, setSelectedTrace] = useState<TraceDetail | null>(null);
  const [sourceFilter, setSourceFilter] = useState<string>('');
  const [loading, setLoading] = useState(true);

  const loadTraces = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const data = await nexrootApi.getTraces(
        sourceFilter ? { telemetry_source: sourceFilter } : undefined
      );
      setTraces(data);
      if (data.length > 0) {
        const targetId =
          selectedTrace && data.some((t) => t.trace_id === selectedTrace.trace_id)
            ? selectedTrace.trace_id
            : data[0].trace_id;
        const detail = await nexrootApi.getTraceDetail(targetId);
        setSelectedTrace(detail);
      } else {
        setSelectedTrace(null);
      }
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    loadTraces();
    const interval = window.setInterval(() => loadTraces(true), 10000);
    return () => window.clearInterval(interval);
  }, [sourceFilter]);

  useLiveTelemetryStream(() => {
    loadTraces(true);
  });

  const selectTrace = async (traceId: string) => {
    const detail = await nexrootApi.getTraceDetail(traceId);
    setSelectedTrace(detail);
  };

  const filtered = traces.filter(
    (t) =>
      t.trace_id.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (t.root_service || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Trace Explorer</h1>
          <p className="text-sm text-slate-400">
            Distributed trace waterfall showing local processing time vs. downstream waiting intervals
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-[#172033] px-3 py-2 text-xs text-white"
          >
            <option value="">All Sources</option>
            <option value="real">Real OpenTelemetry</option>
            <option value="synthetic">Synthetic</option>
            <option value="fault_injection">Fault Injection</option>
            <option value="replay">Incident Replay</option>
          </select>
          <button
            type="button"
            onClick={() => loadTraces()}
            className="rounded-lg border border-slate-700 bg-[#172033] p-2 text-slate-300 hover:bg-slate-800"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        {/* Trace List */}
        <div className="space-y-2 rounded-xl border border-slate-800 bg-[#172033] p-4 xl:col-span-2">
          <h2 className="mb-2 text-sm font-semibold text-white">Ingested Traces ({filtered.length})</h2>
          <div className="max-h-[580px] space-y-2 overflow-y-auto pr-1">
            {filtered.map((t) => (
              <button
                key={t.trace_id}
                type="button"
                onClick={() => selectTrace(t.trace_id)}
                className={`w-full rounded-lg border p-3 text-left transition ${
                  selectedTrace?.trace_id === t.trace_id
                    ? 'border-blue-500 bg-blue-950/20'
                    : 'border-slate-800 bg-[#0B1120] hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-blue-400">{t.trace_id}</span>
                  <div className="flex items-center gap-1.5">
                    {!t.is_complete && (
                      <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] text-amber-300">
                        Incomplete
                      </span>
                    )}
                    <StatusBadge status={t.status} />
                  </div>
                </div>
                <div className="mt-1 text-xs font-medium text-white">
                  {t.root_service} • {t.root_operation}
                </div>
                <div className="mt-1 flex justify-between text-[11px] text-slate-400">
                  <span>{t.duration_ms.toFixed(1)} ms ({t.span_count} spans)</span>
                  <span className="uppercase">{t.telemetry_source}</span>
                </div>
              </button>
            ))}
            {filtered.length === 0 && (
              <div className="py-8 text-center text-xs text-slate-400">No traces found.</div>
            )}
          </div>
        </div>

        {/* Waterfall View */}
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5 xl:col-span-3">
          {selectedTrace ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div>
                  <h2 className="font-mono text-base font-bold text-white">{selectedTrace.trace_id}</h2>
                  <p className="text-xs text-slate-400">
                    Duration: {selectedTrace.duration_ms.toFixed(2)} ms | Completeness:{' '}
                    {(selectedTrace.completeness_score * 100).toFixed(0)}%
                  </p>
                </div>
                <StatusBadge status={selectedTrace.status} />
              </div>

              {selectedTrace.missing_span_notes && (
                <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                  <span>{selectedTrace.missing_span_notes}</span>
                </div>
              )}

              <div className="space-y-2.5">
                {selectedTrace.spans.map((sp) => {
                  const traceDur = Math.max(1, selectedTrace.end_time_ns - selectedTrace.start_time_ns);
                  const leftPct = Math.max(
                    0,
                    ((sp.start_time_ns - selectedTrace.start_time_ns) / traceDur) * 100
                  );
                  const widthPct = Math.max(
                    2,
                    ((sp.end_time_ns - sp.start_time_ns) / traceDur) * 100
                  );
                  const isErr = sp.status === 'error';

                  return (
                    <div key={sp.span_id} className="rounded-lg border border-slate-800 bg-[#0B1120] p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div>
                          <span className="font-bold text-white">{sp.service_name}</span>
                          <span className="ml-2 text-slate-400">{sp.operation_name}</span>
                        </div>
                        <div className="flex items-center gap-3 text-[11px]">
                          <span className="text-slate-300">Total: {sp.duration_ms.toFixed(1)} ms</span>
                          <span className="text-emerald-400">Local: {sp.local_processing_ms.toFixed(1)} ms</span>
                          <span className="text-amber-400">Wait: {sp.waiting_time_ms.toFixed(1)} ms</span>
                        </div>
                      </div>
                      <div className="relative mt-2 h-3 w-full overflow-hidden rounded bg-slate-800/80">
                        <div
                          className={`absolute top-0 h-full rounded ${
                            isErr ? 'bg-red-500' : sp.local_processing_ms > 250 ? 'bg-amber-500' : 'bg-blue-500'
                          }`}
                          style={{ left: `${leftPct}%`, width: `${Math.min(100 - leftPct, widthPct)}%` }}
                        />
                      </div>
                      {sp.error_message && (
                        <div className="mt-1.5 text-[11px] text-red-400">Error: {sp.error_message}</div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center text-sm text-slate-400">
              Select a trace to view its span waterfall.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
