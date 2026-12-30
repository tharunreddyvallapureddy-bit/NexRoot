import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { nexrootApi } from '../services/api';
import type { IncidentOut } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const IncidentsPage: React.FC<{ searchQuery: string }> = ({ searchQuery }) => {
  const navigate = useNavigate();
  const [incidents, setIncidents] = useState<IncidentOut[]>([]);

  useEffect(() => {
    nexrootApi.getIncidents().then(setIncidents);
  }, []);

  const filtered = incidents.filter(
    (inc) =>
      inc.incident_id.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (inc.primary_root_cause || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      inc.title.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Incident History</h1>
        <p className="text-sm text-slate-400">
          Click any incident to open its complete root-cause investigation and evidence
        </p>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-800 text-xs uppercase text-slate-400">
                <th className="pb-3 pr-4">Incident ID</th>
                <th className="pb-3 pr-4">Start Timestamp</th>
                <th className="pb-3 pr-4">Suspected Root Cause</th>
                <th className="pb-3 pr-4">Affected Services</th>
                <th className="pb-3 pr-4">Top-3 Candidates</th>
                <th className="pb-3 pr-4">Severity</th>
                <th className="pb-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {filtered.map((inc) => (
                <tr
                  key={inc.incident_id}
                  onClick={() => navigate(`/root-cause?incident=${inc.incident_id}`)}
                  className="cursor-pointer hover:bg-slate-800/50"
                >
                  <td className="py-3 pr-4 font-mono text-xs font-bold text-blue-400">{inc.incident_id}</td>
                  <td className="py-3 pr-4 text-xs text-slate-300">
                    {inc.started_at.slice(0, 19).replace('T', ' ')}
                  </td>
                  <td className="py-3 pr-4 font-semibold text-white">
                    {inc.primary_root_cause || 'Inconclusive'}
                  </td>
                  <td className="py-3 pr-4 text-xs text-slate-300">{inc.affected_services.length} services</td>
                  <td className="py-3 pr-4 text-xs text-slate-400">
                    {inc.top_three_candidates.join(' > ') || '-'}
                  </td>
                  <td className="py-3 pr-4"><StatusBadge status={inc.severity} /></td>
                  <td className="py-3"><StatusBadge status={inc.status} /></td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-sm text-slate-400">
                    No incidents recorded yet.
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
