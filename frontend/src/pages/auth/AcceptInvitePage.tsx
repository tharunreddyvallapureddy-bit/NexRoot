import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Loader2 } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { nexrootApi } from '../../services/api';

export const AcceptInvitePage: React.FC = () => {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { firebaseUser, refreshSession, selectWorkspace } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const orgId = params.get('org') || '';
  const token = params.get('token') || '';

  const handleAccept = async () => {
    setError(null);
    setBusy(true);
    try {
      await nexrootApi.acceptTeamInvitation(orgId, token);
      await refreshSession();
      selectWorkspace(orgId);
      navigate('/dashboard');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to accept invitation.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F1F5F9] px-4">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <CheckCircle2 className="mx-auto h-10 w-10 text-blue-600" />
        <h1 className="mt-3 text-lg font-bold text-slate-900">Accept Workspace Invitation</h1>
        <p className="mt-1 text-xs text-slate-500">Organization ID: {orgId || 'Missing'}</p>

        {error && <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">{error}</div>}

        {!firebaseUser ? (
          <div className="mt-5 space-y-2 text-xs text-slate-600">
            <p>Please sign in with your invited work email to accept this invitation.</p>
            <Link to="/login" className="inline-block rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white">
              Sign in to Continue
            </Link>
          </div>
        ) : (
          <button
            type="button"
            disabled={busy || !orgId || !token}
            onClick={handleAccept}
            className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {busy && <Loader2 className="h-4 w-4 animate-spin" />}
            Accept &amp; Join Workspace ({firebaseUser.email})
          </button>
        )}
      </div>
    </div>
  );
};
