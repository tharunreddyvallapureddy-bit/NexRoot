import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { createUserWithEmailAndPassword, sendEmailVerification, updateProfile } from 'firebase/auth';
import { Loader2, ShieldCheck } from 'lucide-react';
import { firebaseAuth, IS_DEMO_MODE } from '../../lib/firebase';
import { nexrootApi } from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';

export const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const { firebaseUser, refreshSession } = useAuth();
  const isAlreadySignedIn = Boolean(firebaseUser && (IS_DEMO_MODE || firebaseUser.emailVerified));
  const [step, setStep] = useState(isAlreadySignedIn ? 2 : 1);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Step 1: Personal Info
  const [fullName, setFullName] = useState(firebaseUser?.displayName || '');
  const [email, setEmail] = useState(firebaseUser?.email || '');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  // Step 2: Organization Info
  const [orgName, setOrgName] = useState('');
  const [industry, setIndustry] = useState('E-commerce');
  const [companySize, setCompanySize] = useState('11-50');
  const [country, setCountry] = useState('India');
  const [jobTitle, setJobTitle] = useState('DevOps Engineer');
  const [estimatedServices, setEstimatedServices] = useState(8);

  // Step 3: Workspace Creation
  const [workspaceName, setWorkspaceName] = useState('');
  const [workspaceSlug, setWorkspaceSlug] = useState('');
  const [acceptedTerms, setAcceptedTerms] = useState(false);

  const handleOrgNameChange = (val: string) => {
    setOrgName(val);
    if (!workspaceName) setWorkspaceName(`${val} Workspace`);
    setWorkspaceSlug(
      val
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/(^-|-$)/g, '')
    );
  };

  const handleNext = () => {
    setError(null);
    if (step === 1) {
      if (fullName.trim().length < 2) return setError('Full name is required.');
      if (!email.includes('@')) return setError('Valid work email is required.');
      if (password.length < 6) return setError('Password must be at least 6 characters.');
      if (password !== confirmPassword) return setError('Passwords do not match.');
      setStep(2);
    } else if (step === 2) {
      if (orgName.trim().length < 2) return setError('Organization name is required.');
      setStep(3);
    }
  };

  const handleComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!workspaceSlug.match(/^[a-z0-9-]+$/)) {
      return setError('Workspace slug must contain only lowercase letters, numbers, and hyphens.');
    }
    if (!acceptedTerms) return setError('You must accept the terms of service.');

    setSubmitting(true);
    try {
      let currentUser = firebaseAuth.currentUser;
      const resolvedName = fullName.trim() || currentUser?.displayName || currentUser?.email?.split('@')[0] || 'Admin';

      if (!currentUser) {
        const cred = await createUserWithEmailAndPassword(firebaseAuth, email, password);
        await updateProfile(cred.user, { displayName: resolvedName });
        currentUser = cred.user;
      }

      const orgPayload = {
        full_name: resolvedName,
        organization_name: orgName,
        industry,
        company_size: companySize,
        country,
        job_title: jobTitle,
        estimated_microservices: estimatedServices,
        workspace_name: workspaceName || orgName,
        workspace_slug: workspaceSlug,
        accepted_terms: acceptedTerms,
      };
      if (!IS_DEMO_MODE && !currentUser.emailVerified) {
        localStorage.setItem(`nexroot_pending_org_${currentUser.uid}`, JSON.stringify(orgPayload));
        localStorage.setItem('nexroot_pending_org', JSON.stringify(orgPayload));
        await sendEmailVerification(currentUser);
        navigate('/verify-email');
        return;
      }
      await nexrootApi.registerOrganization(orgPayload);
      localStorage.removeItem(`nexroot_pending_org_${currentUser.uid}`);
      localStorage.removeItem('nexroot_pending_org');
      await refreshSession();
      navigate('/onboarding');
    } catch (err: unknown) {
      const axiosDetail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(axiosDetail || (err instanceof Error ? err.message : 'Registration failed.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F1F5F9] px-4 py-10">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-slate-900">Create Organization Workspace</h1>
              <p className="text-xs text-slate-500">Step {step} of 3</p>
            </div>
          </div>
          <Link to="/login" className="text-xs font-medium text-blue-600 hover:underline">
            Back to Sign in
          </Link>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleComplete} className="mt-5 space-y-4">
          {step === 1 && (
            <>
              <div>
                <label className="text-xs font-medium text-slate-700">Full Name</label>
                <input type="text" value={fullName} onChange={(e) => setFullName(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Work Email</label>
                <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-slate-700">Password</label>
                  <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-700">Confirm Password</label>
                  <input type="password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
                </div>
              </div>
              <button type="button" onClick={handleNext} className="w-full rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700">
                Continue to Organization Info
              </button>
            </>
          )}

          {step === 2 && (
            <>
              <div>
                <label className="text-xs font-medium text-slate-700">Organization Name</label>
                <input type="text" value={orgName} onChange={(e) => handleOrgNameChange(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-slate-700">Industry</label>
                  <input type="text" value={industry} onChange={(e) => setIndustry(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-700">Company Size</label>
                  <select value={companySize} onChange={(e) => setCompanySize(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900">
                    <option value="1-10">1–10</option>
                    <option value="11-50">11–50</option>
                    <option value="51-200">51–200</option>
                    <option value="200+">200+</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="text-xs font-medium text-slate-700">Country</label>
                  <input type="text" value={country} onChange={(e) => setCountry(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-700">Job Title</label>
                  <input type="text" value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-700">Microservices</label>
                  <input type="number" value={estimatedServices} onChange={(e) => setEstimatedServices(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
                </div>
              </div>
              <div className="flex gap-3">
                <button type="button" onClick={() => setStep(1)} className="w-1/3 rounded-lg border border-slate-300 py-2.5 text-sm font-medium text-slate-700">Back</button>
                <button type="button" onClick={handleNext} className="w-2/3 rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700">Continue to Workspace</button>
              </div>
            </>
          )}

          {step === 3 && (
            <>
              <div>
                <label className="text-xs font-medium text-slate-700">Workspace Name</label>
                <input type="text" value={workspaceName} onChange={(e) => setWorkspaceName(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Workspace Slug</label>
                <input type="text" value={workspaceSlug} onChange={(e) => setWorkspaceSlug(e.target.value.toLowerCase())} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm text-slate-900" />
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-600">
                <input type="checkbox" checked={acceptedTerms} onChange={(e) => setAcceptedTerms(e.target.checked)} className="h-4 w-4 accent-blue-600" />
                <span>I accept the NexRoot workspace terms and security policies</span>
              </label>
              <div className="flex gap-3">
                <button type="button" onClick={() => setStep(2)} className="w-1/3 rounded-lg border border-slate-300 py-2.5 text-sm font-medium text-slate-700">Back</button>
                <button type="submit" disabled={submitting} className="flex w-2/3 items-center justify-center gap-2 rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">
                  {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                  Create Workspace
                </button>
              </div>
            </>
          )}
        </form>
      </div>
    </div>
  );
};
