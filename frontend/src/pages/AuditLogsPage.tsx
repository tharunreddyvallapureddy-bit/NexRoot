import React, { useEffect, useState } from 'react';
import { nexrootApi } from '../services/api';
import { useAuth } from '../contexts/AuthContext';

interface AuditItem {
  log_id: string;
  actor_uid: string;
  actor_email?: string;
  action: string;
  resource_type: string;
  resource_id: string;
  timestamp: string | null;
  result: string;
}

export const AuditLogsPage: React.FC = () => {
  const { activeWorkspace } = useAuth();
  const [logs, setLogs] = useState<AuditItem[]>([]);

  useEffect(() => {
    if (activeWorkspace) {
      nexrootApi.getAuditLogs().then(setLogs);
    }
  }, [activeWorkspace?.organization_id]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Audit Logs</h1>
        <p className="text-sm text-slate-400">
          Administrative actions, membership changes, and security events for {activeWorkspace?.organization_name}
        </p>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="pb-2.5 pr-4">Timestamp</th>
                <th className="pb-2.5 pr-4">Actor</th>
                <th className="pb-2.5 pr-4">Action</th>
                <th className="pb-2.5 pr-4">Resource</th>
                <th className="pb-2.5">Result</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {logs.map((l) => (
                <tr key={l.log_id}>
                  <td className="py-2.5 pr-4 font-mono text-slate-300">
                    {l.timestamp ? l.timestamp.slice(0, 19).replace('T', ' ') : '-'}
                  </td>
                  <td className="py-2.5 pr-4 text-white">{l.actor_email || l.actor_uid}</td>
                  <td className="py-2.5 pr-4 font-mono text-blue-400">{l.action}</td>
                  <td className="py-2.5 pr-4 text-slate-300">{l.resource_type}: {l.resource_id}</td>
                  <td className="py-2.5 capitalize text-emerald-400">{l.result}</td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-slate-400">No audit logs recorded yet.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
