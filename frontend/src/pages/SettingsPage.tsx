import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bell,
  Check,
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
import type { AppSettings, ThemePreset } from '../hooks/useAppSettings';

interface Props {
  settings: AppSettings;
  onUpdate: <K extends keyof AppSettings>(key: K, value: AppSettings[K]) => void;
  onReset: () => void;
}

export const SettingsPage: React.FC<Props> = ({ settings, onUpdate, onReset }) => {
  const navigate = useNavigate();
  const [savedBanner, setSavedBanner] = useState(false);

  const handleChange = <K extends keyof AppSettings>(key: K, value: AppSettings[K]) => {
    onUpdate(key, value);
    setSavedBanner(true);
    setTimeout(() => setSavedBanner(false), 2000);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Website Settings</h1>
          <p className="text-sm text-slate-400">
            Customize appearance, theme, notifications, auto-refresh, and quick access to Help &amp; F&amp;Q
          </p>
        </div>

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
      </div>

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
                <option value="staging">Staging</option>
                <option value="development">Development</option>
                <option value="fault-lab">Fault Lab</option>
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
            <div>
              <label className="text-xs font-medium text-slate-300">Dashboard Auto-Refresh</label>
              <select
                value={settings.autoRefreshSeconds}
                onChange={(e) =>
                  handleChange(
                    'autoRefreshSeconds',
                    Number(e.target.value) as AppSettings['autoRefreshSeconds']
                  )
                }
                className="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
              >
                <option value={0}>Off (Manual refresh)</option>
                <option value={10}>Every 10 seconds</option>
                <option value={30}>Every 30 seconds</option>
                <option value={60}>Every 60 seconds</option>
              </select>
            </div>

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
              onClick={() => navigate('/faq')}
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
    </div>
  );
};
