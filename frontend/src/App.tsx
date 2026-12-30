import React, { useCallback, useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './components/ProtectedRoute';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { useAppSettings } from './hooks/useAppSettings';
import { IS_DEMO_MODE } from './lib/firebase';
import { DashboardLayout } from './layouts/DashboardLayout';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { ConnectInfrastructurePage } from './pages/ConnectInfrastructurePage';
import { FaqPage } from './pages/FaqPage';
import { FaultLabPage } from './pages/FaultLabPage';
import { HelpPage } from './pages/HelpPage';
import { IncidentsPage } from './pages/IncidentsPage';
import { MetricsPage } from './pages/MetricsPage';
import { OverviewPage } from './pages/OverviewPage';
import { RootCausePage } from './pages/RootCausePage';
import { SettingsPage } from './pages/SettingsPage';
import { SubscriptionPage } from './pages/SubscriptionPage';
import { TeamPage } from './pages/TeamPage';
import { TimelinePage } from './pages/TimelinePage';
import { TopologyPage } from './pages/TopologyPage';
import { TracesPage } from './pages/TracesPage';
import { AccessDeniedPage } from './pages/auth/AccessDeniedPage';
import { AcceptInvitePage } from './pages/auth/AcceptInvitePage';
import { ForgotPasswordPage } from './pages/auth/ForgotPasswordPage';
import { LoginPage } from './pages/auth/LoginPage';
import { OnboardingPage } from './pages/auth/OnboardingPage';
import { RegisterPage } from './pages/auth/RegisterPage';
import { SelectWorkspacePage } from './pages/auth/SelectWorkspacePage';
import { VerifyEmailPage } from './pages/auth/VerifyEmailPage';
import { nexrootApi } from './services/api';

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
        <Route
          path="/audit-logs"
          element={
            <ProtectedRoute permission="audit_logs:view">
              <AuditLogsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/subscription"
          element={
            <ProtectedRoute permission="subscription:manage" allowPendingPlan>
              <SubscriptionPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings"
          element={<SettingsPage settings={settings} onUpdate={updateSetting} onReset={resetSettings} />}
        />
        <Route path="/help" element={<HelpPage />} />
        <Route path="/faq" element={<FaqPage />} />
      </Route>

      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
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
