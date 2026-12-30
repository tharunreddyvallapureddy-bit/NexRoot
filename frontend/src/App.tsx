import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './components/ProtectedRoute';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { useAppSettings } from './hooks/useAppSettings';
import { IS_DEMO_MODE } from './lib/firebase';
import { DashboardLayout } from './layouts/DashboardLayout';
import { nexrootApi } from './services/api';

const ConnectInfrastructurePage = lazy(() => import('./pages/ConnectInfrastructurePage').then((m) => ({ default: m.ConnectInfrastructurePage })));
const FaultLabPage = lazy(() => import('./pages/FaultLabPage').then((m) => ({ default: m.FaultLabPage })));
const HelpPage = lazy(() => import('./pages/HelpPage').then((m) => ({ default: m.HelpPage })));
const IncidentsPage = lazy(() => import('./pages/IncidentsPage').then((m) => ({ default: m.IncidentsPage })));
const MetricsPage = lazy(() => import('./pages/MetricsPage').then((m) => ({ default: m.MetricsPage })));
const OverviewPage = lazy(() => import('./pages/OverviewPage').then((m) => ({ default: m.OverviewPage })));
const RootCausePage = lazy(() => import('./pages/RootCausePage').then((m) => ({ default: m.RootCausePage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));
const TeamPage = lazy(() => import('./pages/TeamPage').then((m) => ({ default: m.TeamPage })));
const TimelinePage = lazy(() => import('./pages/TimelinePage').then((m) => ({ default: m.TimelinePage })));
const TopologyPage = lazy(() => import('./pages/TopologyPage').then((m) => ({ default: m.TopologyPage })));
const TracesPage = lazy(() => import('./pages/TracesPage').then((m) => ({ default: m.TracesPage })));
const AccessDeniedPage = lazy(() => import('./pages/auth/AccessDeniedPage').then((m) => ({ default: m.AccessDeniedPage })));
const AcceptInvitePage = lazy(() => import('./pages/auth/AcceptInvitePage').then((m) => ({ default: m.AcceptInvitePage })));
const ForgotPasswordPage = lazy(() => import('./pages/auth/ForgotPasswordPage').then((m) => ({ default: m.ForgotPasswordPage })));
const LoginPage = lazy(() => import('./pages/auth/LoginPage').then((m) => ({ default: m.LoginPage })));
const OnboardingPage = lazy(() => import('./pages/auth/OnboardingPage').then((m) => ({ default: m.OnboardingPage })));
const RegisterPage = lazy(() => import('./pages/auth/RegisterPage').then((m) => ({ default: m.RegisterPage })));
const SelectWorkspacePage = lazy(() => import('./pages/auth/SelectWorkspacePage').then((m) => ({ default: m.SelectWorkspacePage })));
const VerifyEmailPage = lazy(() => import('./pages/auth/VerifyEmailPage').then((m) => ({ default: m.VerifyEmailPage })));

const AppRoutes: React.FC = () => {
  const { settings, resolvedTheme, updateSetting, resetSettings } = useAppSettings();
  const { activeWorkspace, isDemoWorkspace } = useAuth();
  const [systemHealth, setSystemHealth] = useState<'healthy' | 'degraded' | 'critical'>('healthy');
  const [activeIncidents, setActiveIncidents] = useState(0);
  const [searchQuery, setSearchQuery] = useState('');

  const refreshGlobal = useCallback(async () => {
    if (!activeWorkspace) return;
    try {
      const ov = await nexrootApi.getOverview();
      setActiveIncidents(ov.active_incidents);
      if (ov.critical_services > 0) setSystemHealth('critical');
      else if (ov.degraded_services > 0) setSystemHealth('degraded');
      else setSystemHealth('healthy');
    } catch {
      // Ignore if backend is offline
    }
  }, [activeWorkspace?.organization_id]);

  useEffect(() => {
    refreshGlobal();
  }, [refreshGlobal]);

  const orgKey = activeWorkspace?.organization_id || 'no-org';

  return (
    <Suspense
      fallback={
        <div className="flex h-screen items-center justify-center bg-[#F1F5F9] text-sm font-medium text-slate-500">
          Loading NexRoot...
        </div>
      }
    >
      <Routes>
      {/* Public Auth Routes */}
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/accept-invite" element={<AcceptInvitePage />} />
      <Route path="/select-workspace" element={<SelectWorkspacePage />} />
      <Route path="/onboarding" element={<OnboardingPage />} />
      <Route path="/access-denied" element={<AccessDeniedPage />} />

      {/* Protected Workspace Routes (keyed by orgId so switching orgs clears previous org state) */}
      <Route
        key={orgKey}
        element={
          <ProtectedRoute>
            <DashboardLayout
              systemHealth={systemHealth}
              activeIncidents={activeIncidents}
              searchQuery={searchQuery}
              onSearchChange={setSearchQuery}
              defaultEnvironment={settings.defaultEnvironment}
              theme={resolvedTheme}
            />
          </ProtectedRoute>
        }
      >
        <Route path="/dashboard" element={<OverviewPage searchQuery={searchQuery} onRefreshGlobal={refreshGlobal} />} />
        <Route path="/dependencies" element={<TopologyPage searchQuery={searchQuery} />} />
        <Route path="/topology" element={<Navigate to="/dependencies" replace />} />
        <Route path="/root-cause" element={<RootCausePage onRefreshGlobal={refreshGlobal} />} />
        <Route path="/timeline" element={<TimelinePage />} />
        <Route path="/traces" element={<TracesPage searchQuery={searchQuery} />} />
        <Route path="/services" element={<MetricsPage />} />
        <Route path="/metrics" element={<Navigate to="/services" replace />} />
        <Route
          path="/fault-lab"
          element={
            isDemoWorkspace ? (
              <ProtectedRoute permission="simulations:run">
                <FaultLabPage onRefreshGlobal={refreshGlobal} />
              </ProtectedRoute>
            ) : (
              <Navigate to="/dashboard" replace />
            )
          }
        />
        <Route path="/incidents" element={<IncidentsPage searchQuery={searchQuery} />} />
        <Route
          path="/integrations"
          element={
            <ProtectedRoute permission="integrations:view">
              <ConnectInfrastructurePage />
            </ProtectedRoute>
          }
        />
        <Route path="/connect" element={<Navigate to="/integrations" replace />} />
        <Route
          path="/team"
          element={
            <ProtectedRoute permission="team:view">
              <TeamPage />
            </ProtectedRoute>
          }
        />
        <Route path="/audit-logs" element={<Navigate to="/settings?tab=audit-logs" replace />} />
        <Route path="/subscription" element={<Navigate to="/settings?tab=subscription" replace />} />
        <Route
          path="/settings"
          element={<SettingsPage settings={settings} onUpdate={updateSetting} onReset={resetSettings} />}
        />
        <Route path="/help" element={<HelpPage />} />
        <Route path="/faq" element={<Navigate to="/settings?tab=faq" replace />} />
      </Route>

      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Suspense>
  );
};

export const App: React.FC = () => (
  <BrowserRouter>
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  </BrowserRouter>
);

export default App;
