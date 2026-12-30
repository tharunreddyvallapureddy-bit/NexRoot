import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Building2,
  Clock,
  CreditCard,
  FileText,
  FlaskConical,
  GitFork,
  HelpCircle,
  History,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Plug,
  Search,
  Settings,
  ShieldCheck,
  User,
  Users,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { IS_DEMO_MODE } from '../lib/firebase';

interface Props {
  systemHealth: 'healthy' | 'degraded' | 'critical';
  activeIncidents: number;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  defaultEnvironment?: string;
  theme?: 'light' | 'dark';
}

const navItems = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/dependencies', label: 'Service Topology', icon: GitFork },
  { to: '/root-cause', label: 'Root Cause Analysis', icon: AlertTriangle },
  { to: '/timeline', label: 'Error Timeline', icon: Clock },
  { to: '/traces', label: 'Trace Explorer', icon: Activity, hideForRoles: ['viewer'] },
  { to: '/services', label: 'Metrics & Services', icon: BarChart3 },
  { to: '/fault-lab', label: 'Fault Injection Lab', icon: FlaskConical, perm: 'simulations:run', demoOnly: true },
  { to: '/incidents', label: 'Incident History', icon: History },
  { to: '/integrations', label: 'Integrations (OTLP)', icon: Plug, perm: 'integrations:view' },
  { to: '/team', label: 'Team & Members', icon: Users, perm: 'team:view' },
  { to: '/audit-logs', label: 'Audit Logs', icon: FileText, perm: 'audit_logs:view' },
  { to: '/subscription', label: 'Subscription', icon: CreditCard, perm: 'subscription:manage' },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/help', label: 'Help', icon: MessageSquare },
  { to: '/faq', label: 'F&Q', icon: HelpCircle },
];

export const DashboardLayout: React.FC<Props> = ({
  systemHealth,
  activeIncidents,
  searchQuery,
  onSearchChange,
  defaultEnvironment = 'production',
  theme = 'dark',
}) => {
  const navigate = useNavigate();
  const { session, activeWorkspace, isDemoWorkspace, selectWorkspace, logout, hasPermission } = useAuth();
  const [env, setEnv] = useState(defaultEnvironment);

  React.useEffect(() => {
    setEnv(defaultEnvironment);
  }, [defaultEnvironment]);

  const visibleNavItems = navItems.filter((item) => {
    if (item.demoOnly && !isDemoWorkspace) return false;
    if (item.to === '/subscription' && IS_DEMO_MODE) return false;
    if (item.hideForRoles && activeWorkspace && item.hideForRoles.includes(activeWorkspace.role)) return false;
    if (item.perm && !hasPermission(item.perm)) return false;
    return true;
  });

  const rootBg = theme === 'light' ? 'bg-[#F1F5F9]' : 'bg-[#0B1120]';

  const healthBadge =
    systemHealth === 'critical'
      ? { bg: 'bg-red-500/15 text-red-400 border-red-500/30', dot: 'bg-red-500', label: 'Critical' }
      : systemHealth === 'degraded'
      ? { bg: 'bg-amber-500/15 text-amber-400 border-amber-500/30', dot: 'bg-amber-500', label: 'Degraded' }
      : { bg: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30', dot: 'bg-emerald-500', label: 'Healthy' };

  return (
    <div className={`flex h-screen w-screen overflow-hidden ${rootBg} text-slate-100`}>
      {/* Persistent Sidebar */}
      <aside className="flex w-64 shrink-0 flex-col border-r border-slate-800 bg-[#111827]">
        <div className="flex h-16 items-center gap-3 border-b border-slate-800 px-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600/20 text-blue-400 ring-1 ring-blue-500/40">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-white">NexRoot</div>
            <div className="text-[11px] text-slate-400">Root-Cause Graph Engine</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {activeWorkspace && (
            <div className="mb-3 rounded-lg border border-slate-800 bg-[#0B1120] p-2.5">
              <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                <Building2 className="h-3 w-3 text-blue-400" />
                Active Workspace
              </div>
              <select
                value={activeWorkspace.organization_id}
                onChange={(e) => selectWorkspace(e.target.value)}
                className="mt-1 w-full bg-transparent text-xs font-semibold text-white focus:outline-none"
              >
                {(session?.workspaces || []).map((w) => (
                  <option key={w.organization_id} value={w.organization_id} className="bg-slate-900 text-white">
                    {w.organization_name} ({w.role})
                  </option>
                ))}
              </select>
            </div>
          )}
          {visibleNavItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-600/15 text-blue-400 ring-1 ring-blue-500/30'
                    : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-4 text-xs text-slate-400">
          <div className="flex items-center justify-between">
            <span>OpenTelemetry</span>
            <span className="text-emerald-400">Ready</span>
          </div>
          <div className="mt-1 flex items-center justify-between">
            <span>Active Incidents</span>
            <span className={activeIncidents > 0 ? 'font-semibold text-red-400' : 'text-slate-300'}>
              {activeIncidents}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Top Navigation */}
        <header className="flex h-16 shrink-0 items-center justify-between border-b border-slate-800 bg-[#111827]/80 px-6 backdrop-blur">
          <div className="flex items-center gap-4">
            <select
              value={env}
              onChange={(e) => setEnv(e.target.value)}
              className="rounded-lg border border-slate-700 bg-[#172033] px-3 py-1.5 text-xs font-medium text-slate-200 focus:border-blue-500 focus:outline-none"
            >
              <option value="production">env: production</option>
            </select>

            <div className="relative w-72">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder="Search services, traces, incidents..."
                className="w-full rounded-lg border border-slate-700 bg-[#172033] py-1.5 pl-9 pr-3 text-sm text-slate-200 placeholder-slate-500 focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="flex items-center gap-4">
            <div className={`flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${healthBadge.bg}`}>
              <span className={`h-2 w-2 rounded-full ${healthBadge.dot}`} />
              <span>System: {healthBadge.label}</span>
            </div>

            <button
              type="button"
              title="Notifications"
              className="relative rounded-lg border border-slate-700 bg-[#172033] p-2 text-slate-300 hover:bg-slate-800"
            >
              <Bell className="h-4 w-4" />
              {activeIncidents > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-red-500 text-[10px] font-bold text-white">
                  {activeIncidents}
                </span>
              )}
            </button>

            <div className="flex items-center gap-2 rounded-lg border border-slate-700 bg-[#172033] px-3 py-1.5 text-xs text-slate-200">
              <User className="h-4 w-4 text-blue-400" />
              <span className="max-w-[120px] truncate">{session?.full_name || 'User'}</span>
              {activeWorkspace && (
                <span className="rounded bg-blue-600/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-blue-400">
                  {activeWorkspace.role}
                </span>
              )}
            </div>

            <button
              type="button"
              title="Sign out"
              onClick={async () => {
                await logout();
                navigate('/login');
              }}
              className="rounded-lg border border-slate-700 bg-[#172033] p-2 text-slate-300 hover:bg-slate-800"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
