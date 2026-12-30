import { useEffect, useState } from 'react';

export type ThemePreset = 'light' | 'dark' | 'system';

export interface AppSettings {
  theme: ThemePreset;
  defaultEnvironment: 'production' | 'staging' | 'development' | 'fault-lab';
  autoRefreshSeconds: 0 | 10 | 30 | 60;
  enableNotifications: boolean;
  showEvidenceBars: boolean;
  highlightEarliestEvent: boolean;
}

export const DEFAULT_SETTINGS: AppSettings = {
  theme: 'light',
  defaultEnvironment: 'production',
  autoRefreshSeconds: 30,
  enableNotifications: true,
  showEvidenceBars: true,
  highlightEarliestEvent: true,
};

const STORAGE_KEY = 'nexroot_app_settings';
const VALID_THEMES: ThemePreset[] = ['light', 'dark', 'system'];

export function loadAppSettings(): AppSettings {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    const parsed = JSON.parse(raw);
    const theme: ThemePreset = VALID_THEMES.includes(parsed.theme)
      ? parsed.theme
      : DEFAULT_SETTINGS.theme;
    return { ...DEFAULT_SETTINGS, ...parsed, theme };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

function getSystemPrefersDark(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return true;
  return window.matchMedia('(prefers-color-scheme: dark)').matches;
}

export function useAppSettings() {
  const [settings, setSettings] = useState<AppSettings>(loadAppSettings);
  const [systemDark, setSystemDark] = useState<boolean>(getSystemPrefersDark);

  useEffect(() => {
    if (!window.matchMedia) return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const handler = (e: MediaQueryListEvent) => setSystemDark(e.matches);
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, []);

  const resolvedTheme: 'light' | 'dark' =
    settings.theme === 'system' ? (systemDark ? 'dark' : 'light') : settings.theme;

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch {
      // Ignore storage errors
    }

    const root = document.documentElement;
    if (resolvedTheme === 'dark') {
      root.classList.add('dark');
      document.body.style.backgroundColor = '#0B1120';
      document.body.style.color = '#F8FAFC';
    } else {
      root.classList.remove('dark');
      document.body.style.backgroundColor = '#F1F5F9';
      document.body.style.color = '#0F172A';
    }
  }, [settings, resolvedTheme]);

  const updateSetting = <K extends keyof AppSettings>(key: K, value: AppSettings[K]) => {
    setSettings((prev) => ({ ...prev, [key]: value }));
  };

  const resetSettings = () => {
    setSettings(DEFAULT_SETTINGS);
  };

  return { settings, resolvedTheme, updateSetting, resetSettings };
}
