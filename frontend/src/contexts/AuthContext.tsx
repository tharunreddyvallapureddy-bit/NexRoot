import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { onAuthStateChanged, signOut, type User } from 'firebase/auth';
import { firebaseAuth, IS_DEMO_MODE } from '../lib/firebase';
import { nexrootApi, setApiAuthContext } from '../services/api';

export type RoleType = 'admin' | 'engineer' | 'developer' | 'viewer';

export interface WorkspaceSummary {
  organization_id: string;
  organization_name: string;
  workspace_slug: string;
  industry: string;
  plan: string | null;
  subscription_status: string;
  is_demo_org?: boolean;
  role: RoleType;
  assigned_service_ids: string[];
  status: string;
}

export interface SessionData {
  uid: string;
  email: string;
  full_name: string;
  email_verified: boolean;
  mode: 'demo' | 'live';
  preferred_organization_id: string | null;
  workspaces: WorkspaceSummary[];
}

interface AuthContextValue {
  firebaseUser: User | null;
  session: SessionData | null;
  activeWorkspace: WorkspaceSummary | null;
  isDemoWorkspace: boolean;
  sessionError: string | null;
  loading: boolean;
  refreshSession: () => Promise<SessionData | null>;
  selectWorkspace: (orgId: string) => void;
  logout: () => Promise<void>;
  hasPermission: (perm: string) => boolean;
}

const ROLE_PERMS: Record<RoleType, Set<string>> = {
  admin: new Set([
    'org:manage', 'team:manage', 'team:view', 'integrations:manage', 'integrations:view',
    'tokens:manage', 'services:view_all', 'traces:view_all', 'incidents:manage',
    'incidents:view', 'root_cause:view', 'simulations:run', 'audit_logs:view', 'subscription:manage',
  ]),
  engineer: new Set([
    'integrations:manage', 'integrations:view', 'tokens:manage', 'services:view_all',
    'traces:view_all', 'incidents:manage', 'incidents:view', 'root_cause:view',
    'simulations:run', 'team:view',
  ]),
  developer: new Set([
    'services:view_assigned', 'traces:view_assigned', 'incidents:view', 'root_cause:view_assigned',
  ]),
  viewer: new Set(['services:view_summary', 'incidents:view']),
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [firebaseUser, setFirebaseUser] = useState<User | null>(null);
  const [session, setSession] = useState<SessionData | null>(null);
  const [activeOrgId, setActiveOrgId] = useState<string | null>(null);
  const activeOrgIdRef = useRef<string | null>(null);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshSession = useCallback(async (): Promise<SessionData | null> => {
    const user = firebaseAuth.currentUser;
    if (!user) {
      setSession(null);
      setActiveOrgId(null);
      activeOrgIdRef.current = null;
      setApiAuthContext(null);
      setSessionError(null);
      return null;
    }
    try {
      setSessionError(null);
      const data = await nexrootApi.syncAuthSession();
      setSession(data);
      const currentOrg = activeOrgIdRef.current;
      const preferred =
        data.workspaces.find((w) => w.organization_id === currentOrg) ||
        data.workspaces.find((w) => w.organization_id === data.preferred_organization_id) ||
        (data.workspaces.length >= 1 ? data.workspaces[0] : null);
      const nextOrgId = preferred ? preferred.organization_id : null;
      setActiveOrgId(nextOrgId);
      activeOrgIdRef.current = nextOrgId;
      setApiAuthContext(nextOrgId);
      return data;
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        (err instanceof Error ? err.message : 'Unable to reach NexRoot backend.');
      setSessionError(detail);
      setSession(null);
      setActiveOrgId(null);
      activeOrgIdRef.current = null;
      setApiAuthContext(null);
      return null;
    }
  }, []);

  useEffect(() => {
    const apiBase = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '');
    fetch(`${apiBase}/health`).catch(() => {});

    const unsub = onAuthStateChanged(firebaseAuth, async (user) => {
      setFirebaseUser(user);
      if (user) {
        await refreshSession();
      } else {
        setSession(null);
        setActiveOrgId(null);
        activeOrgIdRef.current = null;
        setApiAuthContext(null);
        setSessionError(null);
      }
      setLoading(false);
    });
    return () => unsub();
  }, [refreshSession]);

  const selectWorkspace = useCallback((orgId: string) => {
    // Clear previous org context before switching
    setActiveOrgId(orgId);
    activeOrgIdRef.current = orgId;
    setApiAuthContext(orgId);
  }, []);

  const logout = useCallback(async () => {
    await signOut(firebaseAuth);
    setSession(null);
    setActiveOrgId(null);
    activeOrgIdRef.current = null;
    setApiAuthContext(null);
    setSessionError(null);
  }, []);

  const activeWorkspace =
    session?.workspaces.find((w) => w.organization_id === activeOrgId) || null;

  const isDemoWorkspace =
    IS_DEMO_MODE ||
    Boolean(activeWorkspace?.is_demo_org) ||
    ['ORG-1001', 'ORG-1002', 'ORG-1003'].includes(activeWorkspace?.organization_id || '');

  const hasPermission = useCallback(
    (perm: string) => {
      if (!activeWorkspace) return false;
      return ROLE_PERMS[activeWorkspace.role]?.has(perm) ?? false;
    },
    [activeWorkspace]
  );

  return (
    <AuthContext.Provider
      value={{
        firebaseUser,
        session,
        activeWorkspace,
        isDemoWorkspace,
        sessionError,
        loading,
        refreshSession,
        selectWorkspace,
        logout,
        hasPermission,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
