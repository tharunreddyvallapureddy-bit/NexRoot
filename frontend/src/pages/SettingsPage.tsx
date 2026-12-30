import React, { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Bell,
  Check,
  CreditCard,
  FileText,
  HelpCircle,
  MessageSquare,
  Monitor,
  Moon,
  Palette,
  Plug,
  RotateCcw,
  Sliders,
  Sun,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { IS_DEMO_MODE } from '../lib/firebase';
import type { AppSettings, ThemePreset } from '../hooks/useAppSettings';
import { AuditLogsPage } from './AuditLogsPage';
import { FaqPage } from './FaqPage';
import { SubscriptionPage } from './SubscriptionPage';

interface Props {
  settings: AppSettings;
  onUpdate: <K extends keyof AppSettings>(key: K, value: AppSettings[K]) => void;
  onReset: () => void;
}

type SettingsTab = 'general' | 'subscription' | 'audit-logs' | 'faq';

export const SettingsPage: React.FC<Props> = ({ settings, onUpdate, onReset }) => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { hasPermission } = useAuth();
  const [savedBanner, setSavedBanner] = useState(false);

  const canSubscription = !IS_DEMO_MODE && hasPermission('subscription:manage');
  const canAuditLogs = hasPermission('audit_logs:view');

  const rawTab = (searchParams.get('tab') as SettingsTab | null) || 'general';
  const activeTab: SettingsTab =
    rawTab === 'subscription' && canSubscription
      ? 'subscription'
      : rawTab === 'audit-logs' && canAuditLogs
      ? 'audit-logs'
      : rawTab === 'faq'
      ? 'faq'
      : 'general';

  const setTab = (tab: SettingsTab) => {
    setSearchParams(tab === 'general' ? {} : { tab });
  };

  const handleChange = <K extends keyof AppSettings>(key: K, value: AppSettings[K]) => {
    onUpdate(key, value);
    setSavedBanner(true);
    setTimeout(() => setSavedBanner(false), 2000);
  };

  const tabs: { id: SettingsTab; label: string; icon: React.ComponentType<{ className?: string }>; visible: boolean }[] = [
    { id: 'general', label: 'General', icon: Sliders, visible: true },
    { id: 'subscription', label: 'Subscription', icon: CreditCard, visible: canSubscription },
    { id: 'audit-logs', label: 'Audit Logs', icon: FileText, visible: canAuditLogs },
    { id: 'faq', label: 'F&Q', icon: HelpCircle, visible: true },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Settings</h1>
          <p className="text-sm text-slate-400">
            Customize appearance, notifications, subscription, audit logs, and F&amp;Q
          </p>
        </div>

        {activeTab === 'general' && (
          <div className="flex items-center gap-3">
            {savedBanner && (
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-400">
              <Check className="h-3.5 w-3.5" />
              Preferences saved
            </span>
          )}
          <button
            type="button"
            onClick={() => {
              onReset();
              setSavedBanner(true);
              setTimeout(() => setSavedBanner(false), 2000);
            }}
            className="flex items-center gap-2 rounded-lg border border-slate-700 bg-[#172033] px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset to Defaults
          </button>
        </div>
        )}
      </div>

      {/* Settings Sub-Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-3">
        {tabs
          .filter((t) => t.visible)
          .map((t) => {
            const Icon = t.icon;
            const isActive = activeTab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                  isActive
                    ? 'bg-blue-600 text-white'
                    : 'border border-slate-800 bg-[#172033] text-slate-300 hover:bg-slate-800'
                }`}
              >
                <Icon className="h-4 w-4" />
                {t.label}
              </button>
            );
          })}
      </div>

      {activeTab === 'subscription' && <SubscriptionPage />}
      {activeTab === 'audit-logs' && <AuditLogsPage />}
      {activeTab === 'faq' && <FaqPage />}

      {activeTab === 'general' && (
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Theme & Appearance */}
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <div className="mb-4 flex items-center gap-2">
            <Palette className="h-5 w-5 text-blue-400" />
            <h2 className="text-base font-semibold text-white">Theme &amp; Appearance</h2>
          </div>

          <div className="space-y-4">
            <div>
              <label className="text-xs font-medium text-slate-300">Dashboard Theme</label>
              <div className="mt-2 grid grid-cols-3 gap-2.5">
                {(
                  [
                    ['light', 'Light', Sun],
                    ['dark', 'Dark', Moon],
                    ['system', 'System Default', Monitor],
                  ] as [ThemePreset, string, React.ComponentType<{ className?: string }>][]
                ).map(([id, label, Icon]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => handleChange('theme', id)}
                    className={`flex items-center justify-center gap-2 rounded-lg border p-2.5 text-xs font-medium transition ${
                      settings.theme === id
                        ? 'border-blue-500 bg-blue-600/15 text-blue-500 dark:text-white'
                        : 'border-slate-700 bg-[#0B1120] text-slate-300 hover:border-slate-600'
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="text-xs font-medium text-slate-300">Default Environment</label>
              <select
                value={settings.defaultEnvironment}
                onChange={(e) =>
                  handleChange(
                    'defaultEnvironment',
                    e.target.value as AppSettings['defaultEnvironment']
                  )
                }
                className="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
              >
                <option value="production">Production</option>
              </select>
            </div>
          </div>
        </div>

        {/* Monitoring & Notifications */}
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <div className="mb-4 flex items-center gap-2">
            <Monitor className="h-5 w-5 text-blue-400" />
            <h2 className="text-base font-semibold text-white">Monitoring &amp; Notifications</h2>
          </div>

          <div className="space-y-4">
            <label className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-800 bg-[#0B1120] p-3">
              <div className="flex items-center gap-2.5">
                <Bell className="h-4 w-4 text-blue-400" />
                <div>
                  <div className="text-xs font-semibold text-white">Incident &amp; Toast Notifications</div>
                  <div className="text-[11px] text-slate-400">Show alerts for new incidents and copy actions</div>
                </div>
              </div>
              <input
                type="checkbox"
                checked={settings.enableNotifications}
                onChange={(e) => handleChange('enableNotifications', e.target.checked)}
                className="h-4 w-4 accent-blue-600"
              />
            </label>
          </div>
        </div>

        {/* Root-Cause Display Preferences */}
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <div className="mb-4 flex items-center gap-2">
            <Sliders className="h-5 w-5 text-blue-400" />
            <h2 className="text-base font-semibold text-white">Analysis &amp; Display Preferences</h2>
          </div>

          <div className="space-y-3">
            <label className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-800 bg-[#0B1120] p-3">
              <div>
                <div className="text-xs font-semibold text-white">Show Evidence Signal Bars</div>
                <div className="text-[11px] text-slate-400">Display 5-factor breakdown bars on Top-3 candidate cards</div>
              </div>
              <input
                type="checkbox"
                checked={settings.showEvidenceBars}
                onChange={(e) => handleChange('showEvidenceBars', e.target.checked)}
                className="h-4 w-4 accent-blue-600"
              />
            </label>

            <label className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-800 bg-[#0B1120] p-3">
              <div>
                <div className="text-xs font-semibold text-white">Highlight Earliest Anomaly</div>
                <div className="text-[11px] text-slate-400">Badge the earliest detected event in Error Timeline</div>
              </div>
              <input
                type="checkbox"
                checked={settings.highlightEarliestEvent}
                onChange={(e) => handleChange('highlightEarliestEvent', e.target.checked)}
                className="h-4 w-4 accent-blue-600"
              />
            </label>
          </div>
        </div>

        {/* Help, F&Q & Support Shortcuts */}
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <div className="mb-4 flex items-center gap-2">
            <HelpCircle className="h-5 w-5 text-blue-400" />
            <h2 className="text-base font-semibold text-white">Help, F&amp;Q &amp; Resources</h2>
          </div>

          <div className="space-y-3">
            <button
              type="button"
              onClick={() => navigate('/help')}
              className="flex w-full items-center justify-between rounded-lg border border-slate-800 bg-[#0B1120] p-3 text-left transition hover:border-blue-500/50"
            >
              <div className="flex items-center gap-3">
                <MessageSquare className="h-4 w-4 text-blue-400" />
                <div>
                  <div className="text-xs font-semibold text-white">Help — AI ChatBot</div>
                  <div className="text-[11px] text-slate-400">Ask questions about live incidents, scoring, and setup</div>
                </div>
              </div>
              <span className="text-xs text-blue-400">Open →</span>
            </button>

            <button
              type="button"
              onClick={() => setTab('faq')}
              className="flex w-full items-center justify-between rounded-lg border border-slate-800 bg-[#0B1120] p-3 text-left transition hover:border-blue-500/50"
            >
              <div className="flex items-center gap-3">
                <HelpCircle className="h-4 w-4 text-emerald-400" />
                <div>
                  <div className="text-xs font-semibold text-white">F&amp;Q — Usage Guide</div>
                  <div className="text-[11px] text-slate-400">Learn what each page does and how NexRoot works</div>
                </div>
              </div>
              <span className="text-xs text-blue-400">Open →</span>
            </button>

            <button
              type="button"
              onClick={() => navigate('/connect')}
              className="flex w-full items-center justify-between rounded-lg border border-slate-800 bg-[#0B1120] p-3 text-left transition hover:border-blue-500/50"
            >
              <div className="flex items-center gap-3">
                <Plug className="h-4 w-4 text-amber-400" />
                <div>
                  <div className="text-xs font-semibold text-white">Connect Infrastructure</div>
                  <div className="text-[11px] text-slate-400">Configure OpenTelemetry Collector or Python FastAPI SDK</div>
                </div>
              </div>
              <span className="text-xs text-blue-400">Open →</span>
            </button>
          </div>
        </div>
      </div>
      )}
    </div>
  );
};
