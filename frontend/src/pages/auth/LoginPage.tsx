import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { signInWithEmailAndPassword } from 'firebase/auth';
import { Eye, EyeOff, Loader2, ShieldCheck, Sparkles } from 'lucide-react';
import { configureAuthPersistence, firebaseAuth, IS_DEMO_MODE } from '../../lib/firebase';
import { useAuth } from '../../contexts/AuthContext';

const loginSchema = z.object({
  email: z.string().email('Enter a valid work email address'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
  rememberMe: z.boolean(),
});

type LoginForm = z.infer<typeof loginSchema>;

const DEMO_WORKSPACES = [
  {
    org: 'ShopSphere (E-commerce)',
    accounts: [
      { role: 'Admin', email: 'admin@shopsphere.test', pass: 'ShopAdmin@26' },
      { role: 'Engineer', email: 'devops@shopsphere.test', pass: 'ShopDevOps@26' },
      { role: 'Developer', email: 'developer@shopsphere.test', pass: 'ShopDev@26' },
      { role: 'Viewer', email: 'viewer@shopsphere.test', pass: 'ShopView@26' },
    ],
  },
  {
    org: 'FinStack (FinTech)',
    accounts: [
      { role: 'Admin', email: 'admin@finstack.test', pass: 'FinAdmin@26' },
      { role: 'Engineer', email: 'devops@finstack.test', pass: 'FinDevOps@26' },
      { role: 'Developer', email: 'developer@finstack.test', pass: 'FinDev@26' },
      { role: 'Viewer', email: 'viewer@finstack.test', pass: 'FinView@26' },
    ],
  },
  {
    org: 'CloudCart (Cloud Retail)',
    accounts: [
      { role: 'Admin', email: 'admin@cloudcart.test', pass: 'CartAdmin@26' },
      { role: 'Engineer', email: 'engineer@cloudcart.test', pass: 'CartEng@26' },
    ],
  },
];

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { refreshSession } = useAuth();
  const [showPwd, setShowPwd] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [showDemoModal, setShowDemoModal] = useState(false);
  const [selectedOrgIdx, setSelectedOrgIdx] = useState(0);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { rememberMe: true },
  });

  const performLogin = async (email: string, password: string, rememberMe: boolean) => {
    setAuthError(null);
    try {
      await configureAuthPersistence(rememberMe);
      const cred = await signInWithEmailAndPassword(firebaseAuth, email, password);
      if (!IS_DEMO_MODE && !cred.user.emailVerified) {
        navigate('/verify-email');
        return;
      }
      const sess = await refreshSession();
      if (!sess || sess.workspaces.length === 0) {
        navigate('/onboarding');
      } else if (sess.workspaces.length > 1) {
        navigate('/select-workspace');
      } else {
        navigate('/dashboard');
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Authentication failed. Check your credentials.';
      setAuthError(msg.replace('Firebase: ', ''));
    }
  };

  const onSubmit = (data: LoginForm) => performLogin(data.email, data.password, data.rememberMe);

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F1F5F9] px-4 py-10">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-600 text-white">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">NexRoot</h1>
            <p className="text-xs text-slate-500">Trace the Failure. Find the Root. Restore Faster.</p>
          </div>
        </div>

        {IS_DEMO_MODE && (
          <div className="mt-4 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-800">
            Demo Environment Active (<span className="font-mono">demo-nexroot</span>)
          </div>
        )}

        <h2 className="mt-6 text-lg font-semibold text-slate-900">Sign in to your workspace</h2>

        {authError && (
          <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {authError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-4 space-y-4">
          <div>
            <label className="text-xs font-medium text-slate-700">Work Email</label>
            <input
              type="email"
              {...register('email')}
              placeholder="name@company.com"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
            />
            {errors.email && <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>}
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label className="text-xs font-medium text-slate-700">Password</label>
              <Link to="/forgot-password" className="text-xs font-medium text-blue-600 hover:underline">
                Forgot password?
              </Link>
            </div>
            <div className="relative mt-1">
              <input
                type={showPwd ? 'text' : 'password'}
                {...register('password')}
                placeholder="••••••••"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 pr-10 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPwd(!showPwd)}
                className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600"
              >
                {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {errors.password && <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>}
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input type="checkbox" {...register('rememberMe')} className="h-4 w-4 accent-blue-600" />
            <span>Remember me on this device</span>
          </label>

          <button
            type="submit"
            disabled={isSubmitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Sign in
          </button>
        </form>

        <div className="mt-5 flex items-center justify-between border-t border-slate-200 pt-4 text-xs">
          <span className="text-slate-500">New organization?</span>
          <Link to="/register" className="font-semibold text-blue-600 hover:underline">
            Create organization workspace
          </Link>
        </div>

        <div className="mt-4">
          <button
            type="button"
            onClick={() => setShowDemoModal(!showDemoModal)}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <Sparkles className="h-3.5 w-3.5 text-blue-600" />
            Explore Demo Workspace
          </button>

          {showDemoModal && (
            <div className="mt-3 space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="flex gap-1.5">
                {DEMO_WORKSPACES.map((w, i) => (
                  <button
                    key={w.org}
                    type="button"
                    onClick={() => setSelectedOrgIdx(i)}
                    className={`flex-1 rounded px-2 py-1 text-[11px] font-semibold ${
                      selectedOrgIdx === i ? 'bg-blue-600 text-white' : 'bg-white text-slate-700 border border-slate-200'
                    }`}
                  >
                    {w.org.split(' ')[0]}
                  </button>
                ))}
              </div>
              <div className="grid grid-cols-2 gap-2">
                {DEMO_WORKSPACES[selectedOrgIdx].accounts.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    onClick={() => performLogin(acc.email, acc.pass, true)}
                    className="rounded-md border border-slate-200 bg-white p-2 text-left text-xs hover:border-blue-500"
                  >
                    <div className="font-semibold text-slate-900">{acc.role}</div>
                    <div className="truncate text-[10px] text-slate-500">{acc.email}</div>
                    <div className="truncate font-mono text-[10px] text-slate-400">{acc.pass}</div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
