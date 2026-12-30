import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Cpu, Play, RotateCcw, Sparkles } from 'lucide-react';
import { nexrootApi } from '../services/api';
import type { IncidentAnalysisOut, IncidentOut } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const RootCausePage: React.FC<{ onRefreshGlobal: () => void }> = ({ onRefreshGlobal }) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [incidents, setIncidents] = useState<IncidentOut[]>([]);
  const [analysis, setAnalysis] = useState<IncidentAnalysisOut | null>(null);
  const [loading, setLoading] = useState(false);

  // Interactive Incident Replay state
  const [dbMs, setDbMs] = useState(900);
  const [payMs, setPayMs] = useState(40);
  const [ordMs, setOrdMs] = useState(50);
  const [replaying, setReplaying] = useState(false);

  const selectedId = searchParams.get('incident');

  const loadIncidents = async (targetId?: string | null) => {
    setLoading(true);
    try {
      const list = await nexrootApi.getIncidents();
      setIncidents(list);
      const idToLoad = targetId || (list.length > 0 ? list[0].incident_id : null);
      if (idToLoad) {
        const detail = await nexrootApi.getIncidentAnalysis(idToLoad);
        setAnalysis(detail);
      } else {
        setAnalysis(null);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncidents(selectedId);
  }, [selectedId]);

  const runReplay = async (
    scenarioName: string,
    latencies: Record<string, number>,
    reset = false
  ) => {
    setReplaying(true);
    try {
      const res = await nexrootApi.replayIncident({
        scenario_name: scenarioName,
        service_latencies: latencies,
        reset,
      });
      onRefreshGlobal();
      if (res.analysis) {
        setAnalysis(res.analysis);
        setSearchParams({ incident: res.analysis.incident.incident_id });
        const list = await nexrootApi.getIncidents();
        setIncidents(list);
      } else {
        await loadIncidents(null);
      }
    } finally {
      setReplaying(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Root Cause Analysis</h1>
          <p className="text-sm text-slate-400">
            Explainable multi-signal root-cause ranking and interactive incident replay
          </p>
        </div>

        {incidents.length > 0 && (
          <select
            value={analysis?.incident.incident_id || ''}
            onChange={(e) => setSearchParams({ incident: e.target.value })}
            className="rounded-lg border border-slate-700 bg-[#172033] px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
          >
            {incidents.map((inc) => (
              <option key={inc.incident_id} value={inc.incident_id}>
                {inc.incident_id} — {inc.primary_root_cause || 'Inconclusive'} ({inc.severity})
              </option>
            ))}
          </select>
        )}
      </div>

      {/* Interactive Incident Replay Bar */}
      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-white">Interactive Incident Replay</h2>
            <p className="text-xs text-slate-400">
              Simulate service processing bottlenecks through the live FastAPI + NetworkX + Z-score pipeline
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={replaying}
              onClick={() => {
                setDbMs(900);
                setPayMs(40);
                setOrdMs(50);
                runReplay('Scenario A: Database Bottleneck', {
                  'database-service': 900,
                  'payment-service': 40,
                  'order-service': 50,
                });
              }}
              className="rounded-lg border border-blue-500/40 bg-blue-600/15 px-3 py-1.5 text-xs font-medium text-blue-300 hover:bg-blue-600/25"
            >
              Scenario A: Database Bottleneck
            </button>
            <button
              type="button"
              disabled={replaying}
              onClick={() => {
                setDbMs(45);
                setPayMs(900);
                setOrdMs(50);
                runReplay('Scenario B: Payment Bottleneck', {
                  'database-service': 45,
                  'payment-service': 900,
                  'order-service': 50,
                });
              }}
              className="rounded-lg border border-purple-500/40 bg-purple-600/15 px-3 py-1.5 text-xs font-medium text-purple-300 hover:bg-purple-600/25"
            >
              Scenario B: Payment Bottleneck
            </button>
            <button
              type="button"
              disabled={replaying}
              onClick={() => runReplay('Reset', {}, true)}
              className="flex items-center gap-1 rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-800"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-4">
          <div>
            <label className="text-xs text-slate-400">Database Local (ms)</label>
            <input
              type="number"
              value={dbMs}
              onChange={(e) => setDbMs(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-slate-400">Payment Local (ms)</label>
            <input
              type="number"
              value={payMs}
              onChange={(e) => setPayMs(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-slate-400">Order Local (ms)</label>
            <input
              type="number"
              value={ordMs}
              onChange={(e) => setOrdMs(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div className="flex items-end">
            <button
              type="button"
              disabled={replaying}
              onClick={() =>
                runReplay('Custom Replay Scenario', {
                  'database-service': dbMs,
                  'payment-service': payMs,
                  'order-service': ordMs,
                })
              }
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {replaying ? 'Replaying...' : 'Execute Custom Replay'}
            </button>
          </div>
        </div>
      </div>

      {!analysis && !loading && (
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-8 text-center text-sm text-slate-400">
          No incident selected or detected yet. Use Interactive Incident Replay above or Fault Injection Lab to trigger an investigation.
        </div>
      )}

      {analysis && (
        <>
          {/* Incident Overview */}
          <div className="grid grid-cols-2 gap-4 rounded-xl border border-slate-800 bg-[#172033] p-5 lg:grid-cols-6">
            <div>
              <div className="text-xs text-slate-400">Incident ID</div>
              <div className="mt-1 font-mono text-sm font-bold text-blue-400">{analysis.incident.incident_id}</div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Severity</div>
              <div className="mt-1">
                <StatusBadge status={analysis.incident.severity} />
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Started At</div>
              <div className="mt-1 text-xs font-medium text-slate-200">
                {analysis.incident.started_at.slice(0, 19).replace('T', ' ')}
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Affected Services</div>
              <div className="mt-1 text-sm font-bold text-white">{analysis.incident.affected_services.length}</div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Latency Increase</div>
              <div className="mt-1 text-sm font-bold text-amber-400">
                +{analysis.incident.overall_latency_increase_pct.toFixed(1)}%
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Trace Completeness</div>
              <div className="mt-1 text-sm font-bold text-emerald-400">
                {(analysis.incident.trace_completeness_score * 100).toFixed(0)}%
              </div>
            </div>
          </div>

          {/* Incomplete Trace Warning */}
          {analysis.incomplete_trace_warnings.length > 0 && (
            <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-200">
              <div className="flex items-center gap-2 font-semibold">
                <AlertTriangle className="h-4 w-4 text-amber-400" />
                Incomplete Trace Telemetry Detected
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs">
                {analysis.incomplete_trace_warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Top 3 Suspected Root Causes */}
          <div>
            <h2 className="mb-3 text-base font-semibold text-white">Top Three Suspected Root Causes</h2>
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
              {analysis.candidates.map((cand) => {
                const isPrimary = cand.rank === 1;
                return (
                  <div
                    key={cand.service_name}
                    className={`rounded-xl border p-5 ${
                      isPrimary
                        ? 'border-red-500/60 bg-red-950/15 ring-1 ring-red-500/30'
                        : 'border-slate-800 bg-[#172033]'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="rounded-md bg-slate-800 px-2.5 py-1 text-xs font-bold text-slate-200">
                        Rank #{cand.rank}
                      </span>
                      <span className="text-sm font-bold text-blue-400">
                        Score: {cand.total_score.toFixed(1)} pts
                      </span>
                    </div>
                    <div className="mt-3 flex items-center gap-2">
                      <Cpu className={`h-5 w-5 ${isPrimary ? 'text-red-400' : 'text-slate-400'}`} />
                      <h3 className="text-lg font-bold text-white">{cand.service_name}</h3>
                    </div>

                    <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
                      <div className="rounded-lg bg-[#0B1120] p-2.5">
                        <div className="text-slate-400">Current Local</div>
                        <div className="font-semibold text-white">{cand.current_local_ms.toFixed(1)} ms</div>
                      </div>
                      <div className="rounded-lg bg-[#0B1120] p-2.5">
                        <div className="text-slate-400">Baseline Local</div>
                        <div className="font-semibold text-emerald-400">{cand.baseline_local_ms.toFixed(1)} ms</div>
                      </div>
                      <div className="rounded-lg bg-[#0B1120] p-2.5">
                        <div className="text-slate-400">Waiting Time</div>
                        <div className="font-semibold text-amber-400">{cand.current_waiting_ms.toFixed(1)} ms</div>
                      </div>
                      <div className="rounded-lg bg-[#0B1120] p-2.5">
                        <div className="text-slate-400">Error Onset</div>
                        <div className="truncate font-semibold text-slate-200">
                          {cand.error_onset_at ? cand.error_onset_at.slice(11, 19) : 'N/A'}
                        </div>
                      </div>
                    </div>

                    {/* Evidence Signal Bars */}
                    <div className="mt-4 space-y-1.5 text-[11px]">
                      {[
                        ['Local Anomaly', cand.local_anomaly_score],
                        ['Temporal Precedence', cand.temporal_precedence_score],
                        ['Dependency Evidence', cand.dependency_evidence_score],
                        ['Waiting Propagation', cand.waiting_propagation_score],
                        ['Error Correlation', cand.error_correlation_score],
                      ].map(([label, val]) => (
                        <div key={String(label)}>
                          <div className="flex justify-between text-slate-400">
                            <span>{label}</span>
                            <span className="text-slate-200">{(Number(val) * 100).toFixed(0)}</span>
                          </div>
                          <div className="mt-0.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                            <div
                              className="h-full rounded-full bg-blue-500"
                              style={{ width: `${Math.min(100, Number(val) * 100)}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>

                    <ul className="mt-4 space-y-1.5 border-t border-slate-800 pt-3 text-xs text-slate-300">
                      {cand.evidence.map((ev, i) => (
                        <li key={i} className="flex items-start gap-1.5">
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-400" />
                          <span>{ev}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                );
              })}
            </div>
          </div>

          {/* AI-Powered Root Cause Investigation Summary */}
          <div className="rounded-xl border border-blue-500/30 bg-[#172033] p-6">
            <div className="mb-3 flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-blue-400" />
              <h2 className="text-lg font-bold text-white">AI-Powered Root Cause Investigation Summary</h2>
            </div>
            <pre className="whitespace-pre-wrap rounded-lg border border-slate-800 bg-[#0B1120] p-4 font-sans text-sm leading-relaxed text-slate-200">
              {analysis.investigation_summary}
            </pre>
          </div>
        </>
      )}
    </div>
  );
};
