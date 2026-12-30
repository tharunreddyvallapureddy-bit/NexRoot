import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';

export const AccessDeniedPage: React.FC = () => {
  const navigate = useNavigate();
  return (
    <div className="flex min-h-[70vh] flex-col items-center justify-center text-center">
      <ShieldAlert className="h-12 w-12 text-red-500" />
      <h1 className="mt-3 text-xl font-bold text-slate-900 dark:text-white">Access Denied</h1>
      <p className="mt-1 max-w-md text-sm text-slate-500">
        Your current organization role does not have permission to view this resource. Contact your organization Admin if you need elevated access.
      </p>
      <button
        type="button"
        onClick={() => navigate('/dashboard')}
        className="mt-5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
      >
        Return to Dashboard
      </button>
    </div>
  );
};
