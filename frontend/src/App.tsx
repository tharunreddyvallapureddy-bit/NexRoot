import React, { useCallback, useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { useAppSettings } from './hooks/useAppSettings';
import { DashboardLayout } from './layouts/DashboardLayout';
import { ConnectInfrastructurePage } from './pages/ConnectInfrastructurePage';
import { FaultLabPage } from './pages/FaultLabPage';
import { FaqPage } from './pages/FaqPage';
import { HelpPage } from './pages/HelpPage';
import { IncidentsPage } from './pages/IncidentsPage';
import { MetricsPage } from './pages/MetricsPage';
import { OverviewPage } from './pages/OverviewPage';
import { RootCausePage } from './pages/RootCausePage';
import { SettingsPage } from './pages/SettingsPage';
import { TimelinePage } from './pages/TimelinePage';
import { TopologyPage } from './pages/TopologyPage';
import { TracesPage } from './pages/TracesPage';
import { nexrootApi } from './services/api';

export const App: React.FC = () => {
  const { settings, resolvedTheme, updateSetting, resetSettings } = useAppSettings();
  const [systemHealth, setSystemHealth] = useState<'healthy' | 'degraded' | 'critical'>('healthy');
  const [activeIncidents, setActiveIncidents] = useState(0);
  const [searchQuery, setSearchQuery] = useState('');

  const refreshGlobal = useCallback(async () => {
    try {
      const ov = await nexrootApi.getOverview();
      setActiveIncidents(ov.active_incidents);
      if (ov.critical_services > 0) setSystemHealth('critical');
      else if (ov.degraded_services > 0) setSystemHealth('degraded');
      else setSystemHealth('healthy');
    } catch {
      // Ignore if backend is offline
    }
  }, []);

  useEffect(() => {
    refreshGlobal();
  }, [refreshGlobal]);

  return (
    <BrowserRouter>
      <Routes>
        <Route
          element={
            <DashboardLayout
              systemHealth={systemHealth}
              activeIncidents={activeIncidents}
              searchQuery={searchQuery}
              onSearchChange={setSearchQuery}
              defaultEnvironment={settings.defaultEnvironment}
              theme={resolvedTheme}
            />
          }
        >
          <Route path="/" element={<OverviewPage searchQuery={searchQuery} onRefreshGlobal={refreshGlobal} />} />
          <Route path="/topology" element={<TopologyPage searchQuery={searchQuery} />} />
          <Route path="/root-cause" element={<RootCausePage onRefreshGlobal={refreshGlobal} />} />
          <Route path="/timeline" element={<TimelinePage />} />
          <Route path="/traces" element={<TracesPage searchQuery={searchQuery} />} />
          <Route path="/metrics" element={<MetricsPage />} />
          <Route path="/fault-lab" element={<FaultLabPage onRefreshGlobal={refreshGlobal} />} />
          <Route path="/incidents" element={<IncidentsPage searchQuery={searchQuery} />} />
          <Route path="/connect" element={<ConnectInfrastructurePage />} />
          <Route
            path="/settings"
            element={
              <SettingsPage
                settings={settings}
                onUpdate={updateSetting}
                onReset={resetSettings}
              />
            }
          />
          <Route path="/help" element={<HelpPage />} />
          <Route path="/faq" element={<FaqPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
};

export default App;
