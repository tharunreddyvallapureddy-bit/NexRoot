import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { sendEmailVerification } from 'firebase/auth';
import { MailCheck } from 'lucide-react';
import { firebaseAuth } from '../../lib/firebase';
import { nexrootApi } from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';

export const VerifyEmailPage: React.FC = () => {
  const navigate = useNavigate();
  const { refreshSession, logout } = useAuth();
  const [msg, setMsg] = useState<string | null>(null);
  const [isError, setIsError] = useState(false);
  const [cooldown, setCooldown] = useState(60);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown]);

  const handleCheck = async () => {
    setIsError(false);
    await firebaseAuth.currentUser?.reload();
    if (firebaseAuth.currentUser?.emailVerified) {
      await firebaseAuth.currentUser.getIdToken(true);
      const uid = firebaseAuth.currentUser.uid;
      const pendingRaw =
        localStorage.getItem(`nexroot_pending_org_${uid}`) ||
        localStorage.getItem('nexroot_pending_org') ||
        sessionStorage.getItem('nexroot_pending_org');
      if (pendingRaw) {
        try {
          await nexrootApi.registerOrganization(JSON.parse(pendingRaw));
          localStorage.removeItem(`nexroot_pending_org_${uid}`);
          localStorage.removeItem('nexroot_pending_org');
          sessionStorage.removeItem('nexroot_pending_org');
        } catch (err: unknown) {
          const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
          setIsError(true);
          setMsg(detail || 'Unable to finalize organization registration.');
          return;
        }
      }
      await refreshSession();
      navigate('/onboarding');
    } else {
      setIsError(true);
      setMsg('Email is not verified yet. Please click the verification link in your Inbox or Spam/Junk folder.');
    }
  };

  const handleResend = async () => {
    if (cooldown > 0 || !firebaseAuth.currentUser) return;
    setIsError(false);
    try {
      await sendEmailVerification(firebaseAuth.currentUser);
      setCooldown(60);
      setMsg(`Verification email sent to ${firebaseAuth.currentUser.email}. Check your Inbox and Spam/Junk folder.`);
    } catch (err: unknown) {
      setIsError(true);
      const errMsg = err instanceof Error ? err.message.replace('Firebase: ', '') : 'Failed to send verification email.';
      setMsg(errMsg);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F1F5F9] px-4">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <MailCheck className="mx-auto h-10 w-10 text-blue-600" />
        <h1 className="mt-3 text-lg font-bold text-slate-900">Verify Your Work Email</h1>
        <p className="mt-2 text-xs text-slate-500">
          Sent to <span className="font-semibold text-slate-700">{firebaseAuth.currentUser?.email || 'your email'}</span>.
          Verified email is required before activating organization ownership in live mode. Please also check your Spam/Junk folder.
        </p>
        {msg && (
          <div
            className={`mt-4 rounded-lg border p-2.5 text-xs ${
              isError
                ? 'border-red-200 bg-red-50 text-red-700'
                : 'border-blue-200 bg-blue-50 text-blue-800'
            }`}
          >
            {msg}
          </div>
        )}
        <div className="mt-5 space-y-2.5">
          <button
            type="button"
            onClick={handleCheck}
            className="w-full rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            I&apos;ve Verified My Email
          </button>
          <button
            type="button"
            disabled={cooldown > 0}
            onClick={handleResend}
            className="w-full rounded-lg border border-slate-300 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {cooldown > 0
              ? `Resend Verification Email (${cooldown}s)`
              : 'Resend Verification Email'}
          </button>
          <button
            type="button"
            onClick={async () => {
              await logout();
              navigate('/login');
            }}
            className="w-full py-1.5 text-xs text-slate-500 hover:underline"
          >
            Sign out
          </button>
        </div>
      </div>
    </div>
  );
};
