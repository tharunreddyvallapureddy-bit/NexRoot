import React, { useEffect, useState } from 'react';
import { Clock, Zap } from 'lucide-react';
import { nexrootApi } from '../services/api';
import type { IncidentOut, TimelineEvent } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const TimelinePage: React.FC = () => {
  const [incidents, setIncidents] = useState<IncidentOut[]>([]);
  const [selectedIncident, setSelectedIncident] = useState<string>('');
  const [serviceFilter, setServiceFilter] = useState<string>('');
  const [typeFilter, setTypeFilter] = useState<string>('');
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [selectedEvent, setSelectedEvent] = useState<TimelineEvent | null>(null);

  useEffect(() => {
    nexrootApi.getIncidents().then((list) => {
      setIncidents(list);
      if (list.length > 0) setSelectedIncident(list[0].incident_id);
    });
  }, []);

  useEffect(() => {
    if (!selectedIncident) return;
    nexrootApi
      .getIncidentTimeline(selectedIncident, {
        service_name: serviceFilter || undefined,
        event_type: typeFilter || undefined,
      })
      .then((evs) => {
        setEvents(evs);
        setSelectedEvent(evs[0] || null);
      });
  }, [selectedIncident, serviceFilter, typeFilter]);

  const services = Array.from(new Set(events.map((e) => e.service_name)));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Error & Anomaly Timeline</h1>
        <p className="text-sm text-slate-400">
          Chronological anomaly sequence highlighting the earliest detected abnormal event
        </p>
      </div>

      <div className="flex flex-wrap gap-3 rounded-xl border border-slate-800 bg-[#172033] p-4">
        <select
          value={selectedIncident}
          onChange={(e) => setSelectedIncident(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-xs text-white"
        >
          {incidents.length === 0 && <option value="">No Incidents</option>}
          {incidents.map((inc) => (
            <option key={inc.incident_id} value={inc.incident_id}>
              {inc.incident_id} — {inc.primary_root_cause || 'Inconclusive'}
            </option>
          ))}
        </select>

        <select
          value={serviceFilter}
          onChange={(e) => setServiceFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-xs text-white"
        >
          <option value="">All Services</option>
          {services.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>

        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-xs text-white"
        >
          <option value="">All Event Types</option>
          <option value="local_processing">Local Processing Anomaly</option>
          <option value="waiting_time">Waiting Time Anomaly</option>
          <option value="error_rate">Error Rate Anomaly</option>
          <option value="isolation_forest">Isolation Forest Anomaly</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          {events.map((ev) => (
            <button
              key={ev.id}
              type="button"
              onClick={() => setSelectedEvent(ev)}
              className={`w-full rounded-xl border p-4 text-left transition ${
                selectedEvent?.id === ev.id
                  ? 'border-blue-500 bg-blue-950/20'
                  : ev.is_earliest
                  ? 'border-red-500/60 bg-red-950/15'
                  : 'border-slate-800 bg-[#172033] hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Clock className="h-4 w-4 text-blue-400" />
                  <span className="font-mono text-xs text-slate-300">{ev.timestamp}</span>
                  {ev.is_earliest && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-red-500/20 px-2 py-0.5 text-[10px] font-bold uppercase text-red-400">
                      <Zap className="h-3 w-3" /> Earliest Detected
                    </span>
                  )}
                </div>
                <StatusBadge status={ev.severity} />
              </div>
              <div className="mt-2 flex items-center justify-between">
                <span className="text-sm font-bold text-white">{ev.service_name}</span>
                <span className="text-xs text-slate-400">{ev.event_type.replace('_', ' ')}</span>
              </div>
              <div className="mt-1 text-xs text-slate-300">
                Observed: <span className="font-semibold text-white">{ev.observed_value}</span> vs Baseline:{' '}
                <span className="text-emerald-400">{ev.baseline_value}</span> (Z-score: {ev.z_score.toFixed(2)})
              </div>
            </button>
          ))}
          {events.length === 0 && (
            <div className="rounded-xl border border-slate-800 bg-[#172033] p-8 text-center text-sm text-slate-400">
              No timeline events for the selected filter.
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <h2 className="text-base font-semibold text-white">Event Details</h2>
          {selectedEvent ? (
            <div className="mt-4 space-y-3 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-400">Service</span>
                <span className="font-semibold text-white">{selectedEvent.service_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Anomaly Type</span>
                <span className="font-semibold text-blue-400">{selectedEvent.event_type}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Timestamp</span>
                <span className="font-mono text-slate-200">{selectedEvent.timestamp}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Observed Value</span>
                <span className="font-semibold text-white">{selectedEvent.observed_value}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Baseline Value</span>
                <span className="font-semibold text-emerald-400">{selectedEvent.baseline_value}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Z-Score</span>
                <span className="font-semibold text-amber-400">{selectedEvent.z_score.toFixed(2)}</span>
              </div>
              <pre className="mt-3 rounded-lg bg-[#0B1120] p-3 text-[11px] text-slate-300">
                {JSON.stringify(selectedEvent.details, null, 2)}
              </pre>
            </div>
          ) : (
            <p className="mt-4 text-xs text-slate-400">Select an event to inspect details.</p>
          )}
        </div>
      </div>
    </div>
  );
};
