import React from 'react';
import { Navigate } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { IS_DEMO_MODE } from '../lib/firebase';

interface Props {
  children: React.ReactNode;
  permission?: string;
  allowPendingPlan?: boolean;
}

export const ProtectedRoute: React.FC<Props> = ({
  children,
  permission,
}) => {
  const { firebaseUser, session, activeWorkspace, loading, hasPermission } = useAuth();

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#F1F5F9]">
        <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
      </div>
    );
  }

  if (!firebaseUser) {
    return <Navigate to="/login" replace />;
  }

  if (!IS_DEMO_MODE && !firebaseUser.emailVerified) {
    return <Navigate to="/verify-email" replace />;
  }

  if (!session || session.workspaces.length === 0) {
    return <Navigate to="/onboarding" replace />;
  }

  if (!activeWorkspace) {
    return <Navigate to="/select-workspace" replace />;
  }

  if (permission && !hasPermission(permission)) {
    return <Navigate to="/access-denied" replace />;
  }

  return <>{children}</>;
};
