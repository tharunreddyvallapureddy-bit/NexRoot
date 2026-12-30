import React, { useEffect, useState } from 'react';
import { Check, Copy, Trash2, UserPlus } from 'lucide-react';
import { nexrootApi } from '../services/api';
import { useAuth, type RoleType } from '../contexts/AuthContext';
import { StatusBadge } from '../components/StatusBadge';

interface Member {
  uid: string;
  email: string;
  full_name: string;
  role: RoleType;
  assigned_service_ids: string[];
  status: string;
  joined_at: string | null;
}

interface Invitation {
  invite_id: string;
  email: string;
  role: string;
  assigned_service_ids: string[];
  status: string;
  expires_at: string;
  invite_url?: string;
}

export const TeamPage: React.FC = () => {
  const { hasPermission, activeWorkspace, firebaseUser } = useAuth();
  const canManage = hasPermission('team:manage');

  const [members, setMembers] = useState<Member[]>([]);
  const [invites, setInvites] = useState<Invitation[]>([]);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');

  // Invite form
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<RoleType>('developer');
  const [inviteServices, setInviteServices] = useState('');
  const [latestUrl, setLatestUrl] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  };

  const loadData = async () => {
    const m = await nexrootApi.getTeamMembers();
    setMembers(m);
    if (canManage) {
      const inv = await nexrootApi.getTeamInvitations();
      setInvites(inv);
    }
  };

  useEffect(() => {
    if (activeWorkspace) loadData();
  }, [activeWorkspace?.organization_id]);

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    const svcs = inviteServices
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    const res = await nexrootApi.createTeamInvitation({
      email: inviteEmail,
      role: inviteRole,
      assigned_service_ids: svcs,
    });
    setLatestUrl(res.invite_url || null);
    setInviteEmail('');
    setInviteServices('');
    await loadData();
    showToast('One-time invitation link generated (copy and share manually)');
  };

  const handleRoleChange = async (uid: string, role: RoleType) => {
    await nexrootApi.updateTeamMember(uid, { role });
    await loadData();
    showToast('Member role updated');
  };

  const handleRemove = async (uid: string) => {
    await nexrootApi.removeTeamMember(uid);
    await loadData();
    showToast('Member removed');
  };

  const handleRevokeInvite = async (inviteId: string) => {
    await nexrootApi.revokeTeamInvitation(inviteId);
    await loadData();
    showToast('Invitation revoked');
  };

  const filtered = members.filter(
    (m) =>
      (!roleFilter || m.role === roleFilter) &&
      (m.full_name.toLowerCase().includes(search.toLowerCase()) ||
        m.email.toLowerCase().includes(search.toLowerCase()))
  );

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed right-6 top-20 z-50 flex items-center gap-2 rounded-lg border border-blue-500/40 bg-[#111827] px-4 py-2.5 text-sm text-blue-200 shadow-xl">
          <Check className="h-4 w-4 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      <div>
        <h1 className="text-2xl font-bold text-white">Team &amp; Access Management</h1>
        <p className="text-sm text-slate-400">
          Manage members, RBAC roles, service assignments, and manual copy-and-share invitations
        </p>
      </div>

      {canManage && (
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <div className="mb-3 flex items-center gap-2">
            <UserPlus className="h-4 w-4 text-blue-400" />
            <h2 className="text-sm font-semibold text-white">Invite Employee (48-Hour One-Time Link)</h2>
          </div>
          <form onSubmit={handleInvite} className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <input
              type="email"
              required
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="employee@company.com"
              className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as RoleType)}
              className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
            >
              <option value="admin">Admin</option>
              <option value="engineer">Engineer</option>
              <option value="developer">Developer</option>
              <option value="viewer">Viewer</option>
            </select>
            <input
              type="text"
              value={inviteServices}
              onChange={(e) => setInviteServices(e.target.value)}
              placeholder="Assigned services (comma-separated)"
              className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-2 text-sm text-white"
            />
            <button
              type="submit"
              className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500"
            >
              Generate Invite Link
            </button>
          </form>

          {latestUrl && (
            <div className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-blue-500/30 bg-[#0B1120] p-3 text-xs">
              <span className="truncate font-mono text-blue-300">{latestUrl}</span>
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard.writeText(latestUrl);
                  showToast('Invitation URL copied');
                }}
                className="flex shrink-0 items-center gap-1 rounded bg-blue-600 px-2.5 py-1 font-semibold text-white"
              >
                <Copy className="h-3.5 w-3.5" /> Copy Link
              </button>
            </div>
          )}
        </div>
      )}

      {/* Members Table */}
      <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-white">Organization Members ({filtered.length})</h2>
          <div className="flex gap-2">
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search members..."
              className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-1.5 text-xs text-white"
            />
            <select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              className="rounded-lg border border-slate-700 bg-[#0B1120] px-3 py-1.5 text-xs text-white"
            >
              <option value="">All Roles</option>
              <option value="admin">Admin</option>
              <option value="engineer">Engineer</option>
              <option value="developer">Developer</option>
              <option value="viewer">Viewer</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="pb-2.5 pr-4">Name</th>
                <th className="pb-2.5 pr-4">Email</th>
                <th className="pb-2.5 pr-4">Role</th>
                <th className="pb-2.5 pr-4">Assigned Services</th>
                <th className="pb-2.5 pr-4">Status</th>
                {canManage && <th className="pb-2.5 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {filtered.map((m) => (
                <tr key={m.uid}>
                  <td className="py-2.5 pr-4 font-semibold text-white">{m.full_name}</td>
                  <td className="py-2.5 pr-4 text-slate-300">{m.email}</td>
                  <td className="py-2.5 pr-4">
                    {canManage && m.uid !== firebaseUser?.uid ? (
                      <select
                        value={m.role}
                        onChange={(e) => handleRoleChange(m.uid, e.target.value as RoleType)}
                        className="rounded border border-slate-700 bg-[#0B1120] px-2 py-1 text-xs capitalize text-white"
                      >
                        <option value="admin">admin</option>
                        <option value="engineer">engineer</option>
                        <option value="developer">developer</option>
                        <option value="viewer">viewer</option>
                      </select>
                    ) : (
                      <span className="capitalize text-blue-400">{m.role}</span>
                    )}
                  </td>
                  <td className="py-2.5 pr-4 text-slate-400">
                    {m.assigned_service_ids.length ? m.assigned_service_ids.join(', ') : 'All / N/A'}
                  </td>
                  <td className="py-2.5 pr-4"><StatusBadge status={m.status} /></td>
                  {canManage && (
                    <td className="py-2.5 text-right">
                      {m.uid !== firebaseUser?.uid && (
                        <button
                          type="button"
                          onClick={() => handleRemove(m.uid)}
                          className="rounded border border-red-500/30 bg-red-500/10 px-2 py-1 text-[11px] text-red-400 hover:bg-red-500/20"
                        >
                          <Trash2 className="inline h-3 w-3" /> Remove
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {canManage && invites.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-[#172033] p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Invitations</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 uppercase text-slate-400">
                  <th className="pb-2 pr-4">Email</th>
                  <th className="pb-2 pr-4">Role</th>
                  <th className="pb-2 pr-4">Status</th>
                  <th className="pb-2 pr-4">Expires</th>
                  <th className="pb-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {invites.map((inv) => (
                  <tr key={inv.invite_id}>
                    <td className="py-2 pr-4 text-white">{inv.email}</td>
                    <td className="py-2 pr-4 capitalize text-slate-300">{inv.role}</td>
                    <td className="py-2 pr-4"><StatusBadge status={inv.status} /></td>
                    <td className="py-2 pr-4 text-slate-400">{inv.expires_at.slice(0, 19).replace('T', ' ')}</td>
                    <td className="py-2 text-right">
                      {inv.status === 'pending' && (
                        <button
                          type="button"
                          onClick={() => handleRevokeInvite(inv.invite_id)}
                          className="rounded border border-red-500/30 px-2 py-1 text-[11px] text-red-400"
                        >
                          Revoke
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
