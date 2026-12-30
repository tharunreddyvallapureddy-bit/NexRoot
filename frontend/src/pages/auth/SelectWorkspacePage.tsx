import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Building2 } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';

export const SelectWorkspacePage: React.FC = () => {
  const navigate = useNavigate();
  const { session, selectWorkspace, logout } = useAuth();

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F1F5F9] px-4">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-xl font-bold text-slate-900">Select Workspace</h1>
        <p className="mt-1 text-xs text-slate-500">Choose an authorized organization workspace to enter.</p>
        <div className="mt-5 space-y-3">
          {(session?.workspaces || []).map((w) => (
            <button
              key={w.organization_id}
              type="button"
              onClick={() => {
                selectWorkspace(w.organization_id);
                navigate('/dashboard');
              }}
              className="flex w-full items-center justify-between rounded-lg border border-slate-200 p-4 text-left transition hover:border-blue-500 hover:bg-blue-50/40"
            >
              <div className="flex items-center gap-3">
                <Building2 className="h-5 w-5 text-blue-600" />
                <div>
                  <div className="text-sm font-semibold text-slate-900">{w.organization_name}</div>
                  <div className="text-xs text-slate-500">{w.industry} • {w.organization_id}</div>
                </div>
              </div>
              <span className="rounded-full bg-blue-100 px-2.5 py-0.5 text-xs font-semibold capitalize text-blue-700">
                {w.role}
              </span>
            </button>
          ))}
        </div>
        <button type="button" onClick={logout} className="mt-5 text-xs text-slate-500 hover:underline">
          Sign out
        </button>
      </div>
    </div>
  );
};
