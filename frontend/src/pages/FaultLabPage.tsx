import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, FlaskConical, Play, RotateCcw, Square, XCircle } from 'lucide-react';
import { nexrootApi } from '../services/api';
import type { FaultInjectionStatus } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

const SERVICES = [
  'database-service',
  'payment-service',
  'order-service',
  'inventory-service',
  'auth-service',
  'notification-service',
  'api-gateway',
];

const FAULT_TYPES = [
  { value: 'high_latency', label: 'High Latency' },
  { value: 'database_bottleneck', label: 'Database Bottleneck' },
  { value: 'cpu_spike', label: 'CPU Spike' },
  { value: 'error_injection', label: 'Error Injection' },
  { value: 'dependency_failure', label: 'Dependency Failure' },
  { value: 'memory_pressure', label: 'Memory Pressure' },
];

export const FaultLabPage: React.FC<{ onRefreshGlobal: () => void }> = ({ onRefreshGlobal }) => {
  const navigate = useNavigate();
  const [targetService, setTargetService] = useState('database-service');
  const [faultType, setFaultType] = useState('high_latency');
  const [intensity, setIntensity] = useState(900);
  const [duration, setDuration] = useState(60);
  const [scenarioName, setScenarioName] = useState('Database Latency Spike');
  const [status, setStatus] = useState<FaultInjectionStatus | null>(null);
  const [busy, setBusy] = useState(false);

  const loadStatus = async () => {
    const s = await nexrootApi.getFaultStatus();
    setStatus(s);
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const handleStart = async () => {
    setBusy(true);
    try {
      const res = await nexrootApi.startFaultInjection({
        target_service: targetService,
        fault_type: faultType,
        fault_intensity: intensity,
        duration_seconds: duration,
        scenario_name: scenarioName,
      });
      setStatus(res);
      onRefreshGlobal();
    } finally {
      setBusy(false);
    }
  };

  const handleStop = async () => {
    setBusy(true);
    try {
      const res = await nexrootApi.stopFaultInjection();
      setStatus(res);
      onRefreshGlobal();
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    setBusy(true);
    try {
      const res = await nexrootApi.resetFaultInjection();
      setStatus(res);
      onRefreshGlobal();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Fault Injection Lab</h1>
        <p className="text-sm text-slate-400">
          Inject controlled failures and verify whether NexRoot independently identifies the faulty service from telemetry alone
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Controls */}
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-6">
          <div className="mb-4 flex items-center gap-2">
            <FlaskConical className="h-5 w-5 text-blue-400" />
            <h2 className="text-base font-semibold text-white">Fault Configuration</h2>
          </div>

          <div className="space-y-4">
            <div>
              <label className="text-xs font-medium text-slate-300">Scenario Name</label>
              <input
                type="text"
                value={scenarioName}
                onChange={(e) => setScenarioName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-medium text-slate-300">Target Microservice</label>
                <select
                  value={targetService}
                  onChange={(e) => setTargetService(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                >
                  {SERVICES.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-300">Fault Type</label>
                <select
                  value={faultType}
                  onChange={(e) => setFaultType(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                >
                  {FAULT_TYPES.map((f) => (
                    <option key={f.value} value={f.value}>{f.label}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-medium text-slate-300">Fault Intensity (ms / %)</label>
                <input
                  type="number"
                  value={intensity}
                  onChange={(e) => setIntensity(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-300">Duration (seconds)</label>
                <input
                  type="number"
                  value={duration}
                  onChange={(e) => setDuration(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-3 pt-2">
              <button
                type="button"
                disabled={busy}
                onClick={handleStart}
                className="flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-500 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                Inject Fault
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleStop}
                className="flex items-center gap-2 rounded-lg border border-slate-700 bg-[#0B1120] px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800 disabled:opacity-50"
              >
                <Square className="h-3.5 w-3.5" />
                Stop Fault
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleReset}
                className="flex items-center gap-2 rounded-lg border border-slate-700 bg-[#0B1120] px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800 disabled:opacity-50"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset Scenario
              </button>
            </div>
          </div>
        </div>

        {/* Detection Verification */}
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-6">
          <h2 className="mb-4 text-base font-semibold text-white">Blind Detection Verification</h2>
          {status?.active_scenario ? (
            <div className="space-y-4">
              <div className="rounded-lg border border-slate-800 bg-[#0B1120] p-4">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs text-blue-400">{status.active_scenario.scenario_id}</span>
                  <StatusBadge status={status.active_scenario.status} />
                </div>
                <div className="mt-2 grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <div className="text-slate-400">Ground Truth Target</div>
                    <div className="mt-0.5 font-semibold text-white">{status.active_scenario.target_service}</div>
                  </div>
                  <div>
                    <div className="text-slate-400">Engine Detected</div>
                    <div className="mt-0.5 font-semibold text-blue-400">
                      {status.active_scenario.detected_root_cause || 'Pending'}
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex items-center gap-2">
                  {status.active_scenario.detection_matched ? (
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-400">
                      <CheckCircle2 className="h-4 w-4" />
                      Engine independently identified the injected fault!
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-400">
                      <XCircle className="h-4 w-4" />
                      Detection did not match ground truth.
                    </span>
                  )}
                </div>
              </div>

              {status.latest_analysis && (
                <button
                  type="button"
                  onClick={() => navigate(`/root-cause?incident=${status.latest_analysis!.incident.incident_id}`)}
                  className="w-full rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500"
                >
                  Open Full Investigation ({status.latest_analysis.incident.incident_id})
                </button>
              )}
            </div>
          ) : (
            <div className="py-10 text-center text-sm text-slate-400">
              No active fault injection. Configure a fault on the left and click "Inject Fault".
            </div>
          )}
        </div>
      </div>

      {/* Recent Fault Scenarios */}
      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Fault Injection History</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="pb-2 pr-4">Scenario</th>
                <th className="pb-2 pr-4">Ground Truth</th>
                <th className="pb-2 pr-4">Fault Type</th>
                <th className="pb-2 pr-4">Detected</th>
                <th className="pb-2 pr-4">Match</th>
                <th className="pb-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {(status?.recent_scenarios || []).map((sc) => (
                <tr key={sc.scenario_id}>
                  <td className="py-2.5 pr-4 font-medium text-white">{sc.scenario_name}</td>
                  <td className="py-2.5 pr-4 text-slate-300">{sc.target_service}</td>
                  <td className="py-2.5 pr-4 text-slate-400">{sc.fault_type}</td>
                  <td className="py-2.5 pr-4 text-blue-400">{sc.detected_root_cause || '-'}</td>
                  <td className="py-2.5 pr-4">
                    {sc.detection_matched ? (
                      <span className="text-emerald-400">Matched</span>
                    ) : (
                      <span className="text-amber-400">Mismatch</span>
                    )}
                  </td>
                  <td className="py-2.5"><StatusBadge status={sc.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
