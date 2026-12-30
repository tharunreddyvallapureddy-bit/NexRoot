import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, CreditCard, Loader2, ShieldCheck, X } from 'lucide-react';
import { nexrootApi } from '../services/api';
import { useAuth } from '../contexts/AuthContext';

interface PlanOption {
  name: string;
  price: string;
  services: string;
  retention: string;
}

export const SubscriptionPage: React.FC = () => {
  const navigate = useNavigate();
  const { activeWorkspace, refreshSession, session } = useAuth();
  const [sub, setSub] = useState<{
    current_plan: string | null;
    subscription_status: string;
    active_members: number;
    plans: PlanOption[];
  } | null>(null);

  const [checkoutPlan, setCheckoutPlan] = useState<PlanOption | null>(null);
  const [paymentMethod, setPaymentMethod] = useState<'upi' | 'card' | 'netbanking'>('upi');
  const [payerName, setPayerName] = useState(session?.full_name || '');
  const [paymentRef, setPaymentRef] = useState('');
  const [paying, setPaying] = useState(false);
  const [payError, setPayError] = useState<string | null>(null);
  const [upiLink, setUpiLink] = useState<string | null>(null);
  const [receipt, setReceipt] = useState<{ transaction_id: string; plan: string; amount_inr: number } | null>(null);

  const TIER_RANK: Record<string, number> = { Starter: 1, Professional: 2, Enterprise: 3 };
  const PRICE_NUM: Record<string, number> = { Starter: 2999, Professional: 9999, Enterprise: 29999 };

  const loadSub = () => nexrootApi.getSubscription().then(setSub);

  useEffect(() => {
    if (activeWorkspace) loadSub();
  }, [activeWorkspace?.organization_id]);

  const handleCheckout = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!checkoutPlan) return;
    setPayError(null);
    if (paymentMethod === 'upi' && !/^[\w.\-]{2,}@[a-zA-Z]{2,}$/.test(paymentRef.trim())) {
      setPayError('Enter a valid UPI ID (e.g., name@okicici or user@ybl).');
      return;
    }

    // Generate standard NPCI UPI deep link (no Razorpay required) and open UPI app intent
    if (paymentMethod === 'upi') {
      const amt = PRICE_NUM[checkoutPlan.name] || 2999;
      const tr = `NXR${Date.now()}`;
      const deepLink = `upi://pay?pa=${encodeURIComponent(paymentRef.trim())}&pn=NexRoot&am=${amt}&cu=INR&tn=${encodeURIComponent(`NexRoot ${checkoutPlan.name} Plan`)}&tr=${tr}`;
      setUpiLink(deepLink);
      try {
        window.location.href = deepLink;
      } catch {
        // Ignore if browser blocks custom protocol in desktop test
      }
    }

    setPaying(true);
    try {
      const wasPending = sub?.subscription_status !== 'active';
      const res = await nexrootApi.checkoutSubscriptionPlan({
        plan: checkoutPlan.name,
        payment_method: paymentMethod,
        payer_name: payerName.trim(),
        payment_reference: paymentRef.trim(),
      });
      setReceipt({
        transaction_id: res.transaction_id,
        plan: res.plan,
        amount_inr: res.amount_inr,
      });
      setCheckoutPlan(null);
      setPaymentRef('');
      await loadSub();
      await refreshSession();
      if (wasPending) {
        setTimeout(() => navigate('/integrations'), 1200);
      }
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setPayError(detail || 'Payment checkout failed. Please check your details.');
    } finally {
      setPaying(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
          <CreditCard className="h-6 w-6 text-blue-400" />
          Subscription &amp; Billing
        </h1>
        <p className="text-sm text-slate-400">
          Select a NexRoot plan and complete checkout to activate live OpenTelemetry service connections
        </p>
      </div>

      {receipt && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-sm text-emerald-300">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="h-5 w-5 text-emerald-400" />
            <span>
              Payment successful! Plan <strong>{receipt.plan}</strong> activated (Transaction ID:{' '}
              <span className="font-mono">{receipt.transaction_id}</span>, ₹{receipt.amount_inr.toLocaleString()}).
            </span>
          </div>
          <button type="button" onClick={() => setReceipt(null)} className="text-xs underline">
            Dismiss
          </button>
        </div>
      )}

      {sub && (
        <>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
              <div className="text-xs text-slate-400">Current Plan</div>
              <div className="mt-1 text-xl font-bold text-blue-400">
                {sub.current_plan || 'No Plan Purchased'}
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
              <div className="text-xs text-slate-400">Active Members</div>
              <div className="mt-1 text-xl font-bold text-white">{sub.active_members}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#172033] p-4">
              <div className="text-xs text-slate-400">Live Ingestion Access</div>
              <div
                className={`mt-1 text-sm font-semibold ${
                  sub.subscription_status === 'active' ? 'text-emerald-400' : 'text-amber-400'
                }`}
              >
                {sub.subscription_status === 'active'
                  ? 'Active'
                  : 'Purchase a plan to connect live services'}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
            {sub.plans.map((p) => {
              const isCurrent = p.name === sub.current_plan && sub.subscription_status === 'active';
              const currentRank =
                sub.subscription_status === 'active' && sub.current_plan
                  ? TIER_RANK[sub.current_plan] || 0
                  : 0;
              const isLowerTier = currentRank > (TIER_RANK[p.name] || 0);
              return (
                <div
                  key={p.name}
                  className={`flex flex-col justify-between rounded-xl border p-6 ${
                    isCurrent ? 'border-blue-500 bg-blue-950/15' : 'border-slate-800 bg-[#172033]'
                  }`}
                >
                  <div>
                    <h2 className="text-lg font-bold text-white">{p.name}</h2>
                    <div className="mt-2 text-2xl font-bold text-blue-400">{p.price}</div>
                    <ul className="mt-4 space-y-2 text-xs text-slate-300">
                      <li>• {p.services}</li>
                      <li>• Retention: {p.retention}</li>
                      <li>• OpenTelemetry OTLP/HTTP Ingestion</li>
                    </ul>
                  </div>
                  <button
                    type="button"
                    disabled={isCurrent || isLowerTier}
                    onClick={() => {
                      setPayError(null);
                      setUpiLink(null);
                      setCheckoutPlan(p);
                    }}
                    className={`mt-6 w-full rounded-lg py-2.5 text-xs font-semibold ${
                      isCurrent
                        ? 'bg-emerald-600/20 text-emerald-400'
                        : isLowerTier
                        ? 'cursor-not-allowed bg-slate-800 text-slate-400'
                        : 'bg-blue-600 text-white hover:bg-blue-500'
                    }`}
                  >
                    {isCurrent
                      ? 'Current Plan'
                      : isLowerTier
                      ? 'Included in Current Plan'
                      : 'Buy Plan'}
                  </button>
                </div>
              );
            })}
          </div>
        </>
      )}

      {/* Payment Checkout Modal */}
      {checkoutPlan && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4">
          <div className="w-full max-w-md rounded-xl border border-slate-700 bg-[#172033] p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-blue-400" />
                <h2 className="text-base font-bold text-white">Checkout — {checkoutPlan.name} Plan</h2>
              </div>
              <button
                type="button"
                onClick={() => setCheckoutPlan(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 rounded-lg border border-slate-800 bg-[#0B1120] p-3 text-xs">
              <div className="flex justify-between text-slate-300">
                <span>Selected Plan</span>
                <span className="font-semibold text-white">{checkoutPlan.name}</span>
              </div>
              <div className="mt-1 flex justify-between text-slate-300">
                <span>Billing Amount</span>
                <span className="font-bold text-blue-400">{checkoutPlan.price}</span>
              </div>
              <div className="mt-1 text-[11px] text-slate-400">
                Test / Sandbox Checkout — no real charge applied
              </div>
            </div>

            {payError && (
              <div className="mt-3 rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-400">
                {payError}
              </div>
            )}

            <form onSubmit={handleCheckout} className="mt-4 space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-300">Payment Method</label>
                <div className="mt-1.5 grid grid-cols-3 gap-2">
                  {(
                    [
                      ['upi', 'UPI'],
                      ['card', 'Card'],
                      ['netbanking', 'NetBanking'],
                    ] as const
                  ).map(([id, label]) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setPaymentMethod(id)}
                      className={`rounded-lg border py-2 text-xs font-semibold ${
                        paymentMethod === id
                          ? 'border-blue-500 bg-blue-600/20 text-blue-400'
                          : 'border-slate-700 bg-[#0B1120] text-slate-300'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="text-xs font-medium text-slate-300">Payer / Organization Name</label>
                <input
                  type="text"
                  required
                  value={payerName}
                  onChange={(e) => setPayerName(e.target.value)}
                  placeholder="Enter full name or company"
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-slate-300">
                  {paymentMethod === 'upi'
                    ? 'UPI ID'
                    : paymentMethod === 'card'
                    ? 'Test Card Number (Last 4 or Sandbox)'
                    : 'Bank Reference / Account'}
                </label>
                <input
                  type="text"
                  required
                  value={paymentRef}
                  onChange={(e) => setPaymentRef(e.target.value)}
                  placeholder={
                    paymentMethod === 'upi'
                      ? 'name@upi'
                      : paymentMethod === 'card'
                      ? '4242 •••• •••• 4242'
                      : 'HDFC-TEST-001'
                  }
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
                />
              </div>

              {upiLink && (
                <div className="rounded-lg border border-blue-500/30 bg-[#0B1120] p-2.5 text-xs text-blue-300">
                  UPI Intent triggered:{' '}
                  <a href={upiLink} className="font-semibold underline">
                    Open Connected UPI App
                  </a>
                </div>
              )}

              <button
                type="submit"
                disabled={paying}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
              >
                {paying && <Loader2 className="h-4 w-4 animate-spin" />}
                {paymentMethod === 'upi'
                  ? `Pay via UPI (${checkoutPlan.price.split('/')[0]}) & Activate`
                  : `Pay ${checkoutPlan.price.split('/')[0]} & Activate Plan`}
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
