import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, ArrowRight, Loader2 } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { nexrootApi } from '../../services/api';

const STEPS = [
  { title: '1. Create workspace', done: true, link: '/dashboard' },
  { title: '2. Invite team members', done: false, link: '/team' },
  { title: '3. Create OpenTelemetry integration', done: false, link: '/integrations' },
  { title: '4. Receive first trace', done: false, link: '/traces' },
  { title: '5. Explore service dependencies', done: false, link: '/dependencies' },
];

export const OnboardingPage: React.FC = () => {
  const navigate = useNavigate();
  const { firebaseUser, session, sessionError, refreshSession } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const ensureWorkspace = async () => {
      if (!firebaseUser) {
        setChecking(false);
        return;
      }
      // If pending org exists in localStorage from registration, finalize it automatically
      const pendingRaw =
        localStorage.getItem(`nexroot_pending_org_${firebaseUser.uid}`) ||
        localStorage.getItem('nexroot_pending_org');
      if (pendingRaw && (!session || session.workspaces.length === 0)) {
        try {
          await nexrootApi.registerOrganization(JSON.parse(pendingRaw));
          localStorage.removeItem(`nexroot_pending_org_${firebaseUser.uid}`);
          localStorage.removeItem('nexroot_pending_org');
          await refreshSession();
        } catch {
          // Will fall through to workspace check below
        }
      }
      const latest = session && session.workspaces.length > 0 ? session : await refreshSession();
      if (cancelled) return;
      if (latest && latest.workspaces.length === 0 && !sessionError) {
        navigate('/register', { replace: true });
        return;
      }
      setChecking(false);
    };
    ensureWorkspace();
    return () => {
      cancelled = true;
    };
  }, [firebaseUser?.uid]);

  const handleContinue = async () => {
    setError(null);
    const latest = (await refreshSession()) || session;
    if (!latest || latest.workspaces.length === 0) {
      if (sessionError) {
        setError(`Could not load your workspace from the backend (${sessionError}). Please ensure the backend is running and click Retry.`);
      } else {
        navigate('/register');
      }
      return;
    }
    try {
      await nexrootApi.completeOnboarding();
    } catch {
      // Non-blocking
    }
    navigate('/dashboard');
  };

  if (checking) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F1F5F9]">
        <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F1F5F9] px-4">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-xl font-bold text-slate-900">Workspace Onboarding Checklist</h1>
        <p className="mt-1 text-xs text-slate-500">Complete these steps to start tracing your microservices, or skip to your dashboard.</p>
        {(error || sessionError) && (
          <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            {error || `Unable to sync workspace session: ${sessionError}`}
            <div className="mt-2 flex gap-3">
              <button type="button" onClick={handleContinue} className="font-semibold text-blue-600 hover:underline">Retry</button>
              <button type="button" onClick={() => navigate('/register')} className="font-semibold text-blue-600 hover:underline">Create Workspace</button>
              <button type="button" onClick={() => navigate('/login')} className="font-semibold text-slate-700 hover:underline">Back to Login</button>
            </div>
          </div>
        )}
        <div className="mt-5 space-y-2.5">
          {STEPS.map((s) => (
            <button
              key={s.title}
              type="button"
              onClick={() => navigate(s.link)}
              className="flex w-full items-center justify-between rounded-lg border border-slate-200 px-4 py-3 text-left text-sm hover:border-blue-500"
            >
              <div className="flex items-center gap-2.5">
                <CheckCircle2 className={`h-4 w-4 ${s.done ? 'text-emerald-600' : 'text-slate-300'}`} />
                <span className="font-medium text-slate-800">{s.title}</span>
              </div>
              <ArrowRight className="h-4 w-4 text-slate-400" />
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={handleContinue}
          className="mt-6 w-full rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
        >
          Go to Dashboard
        </button>
      </div>
    </div>
  );
};
