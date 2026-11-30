import React, { useEffect, useState } from 'react';
import { Building2, Database, FileSpreadsheet, ShieldCheck, Upload } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { Card, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge, useToast } from '../components/UIPrimitives';

export default function SettingsAdminPage() {
  const [statusData, setStatusData] = useState(null);
  const [departments, setDepartments] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [users, setUsers] = useState([]);
  const [deptForm, setDeptForm] = useState({ code: '', name: '', head_officer: '', sla_days: 5 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const { user, setLoginModalOpen } = useAuth();
  const { addToast } = useToast();

  const loadAll = async () => {
    setLoading(true);
    setError('');
    try {
      const [st, depts, logs] = await Promise.all([
        api.getAdminStatus(),
        api.getDepartments(),
        api.getAuditLogs(30),
      ]);
      setStatusData(st);
      setDepartments(depts.items || []);
      setAuditLogs(logs.items || []);
      if (user?.role === 'admin') {
        const u = await api.getUsers();
        setUsers(u.items || []);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [user?.role]);

  const handleAddDepartment = async (e) => {
    e.preventDefault();
    if (!user) {
      setLoginModalOpen(true);
      return;
    }
    try {
      await api.createDepartment({ ...deptForm, sla_days: Number(deptForm.sla_days) });
      addToast(`Department ${deptForm.name} added.`, 'success');
      setDeptForm({ code: '', name: '', head_officer: '', sla_days: 5 });
      await loadAll();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleCsvUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!user) {
      setLoginModalOpen(true);
      return;
    }
    try {
      const res = await api.importCsv(file);
      addToast(`CSV imported: ${res.inserted} inserted, ${res.skipped_duplicates} duplicates skipped.`, 'success');
      await loadAll();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  if (loading) {
    return (
      <div>
        <PageHeader title="Settings & Administration" />
        <LoadingSkeleton rows={5} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings & Administration"
        subtitle="System configuration, database & AI engine telemetry, department directory, CSV ingestion, and audit logs."
      />

      {error && <ErrorBanner message={error} onRetry={loadAll} />}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5 text-xs">
        <Card title="Database Connection Status" action={<Database className="w-4 h-4 text-cyan-400" />}>
          <div className="space-y-2">
            <div className="flex justify-between">
              <span className="text-slate-400">Active Backend</span>
              <span className="font-mono text-white uppercase">{statusData?.database?.backend_type}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Fallback Active</span>
              <span className="font-mono text-amber-300">{statusData?.database?.fallback_used ? 'Yes (SQLite)' : 'No'}</span>
            </div>
            {statusData?.database?.fallback_reason && (
              <p className="text-[11px] text-slate-400 pt-1">{statusData.database.fallback_reason}</p>
            )}
          </div>
        </Card>

        <Card title="AI Engine Status" action={<ShieldCheck className="w-4 h-4 text-emerald-400" />}>
          <div className="space-y-2">
            <div className="flex justify-between">
              <span className="text-slate-400">Configured Model</span>
              <span className="font-mono text-white">{statusData?.ai_engine?.configured_model}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Embedding Mode</span>
              <span className="font-mono text-cyan-300">
                {statusData?.ai_engine?.fallback_active ? 'TF-IDF + SVD Fallback' : 'SentenceTransformer'}
              </span>
            </div>
            <div className="text-[11px] text-slate-400 pt-1">
              Weights: Sem {statusData?.weights?.semantic} / Geo {statusData?.weights?.geographic} / Temp {statusData?.weights?.temporal} / XDept {statusData?.weights?.cross_department}
            </div>
          </div>
        </Card>

        <Card title="Dataset & Synthetic Labeling" action={<FileSpreadsheet className="w-4 h-4 text-amber-400" />}>
          <div className="space-y-2">
            <div className="flex justify-between">
              <span className="text-slate-400">Total Indexed</span>
              <span className="font-bold text-white tabular-nums">{statusData?.dataset?.total_complaints}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Synthetic Demo Records</span>
              <span className="font-mono text-amber-300 tabular-nums">{statusData?.dataset?.synthetic_complaints}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Live Submissions</span>
              <span className="font-mono text-emerald-300 tabular-nums">{statusData?.dataset?.live_complaints}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Missing GPS Records</span>
              <span className="font-mono text-slate-300 tabular-nums">{statusData?.dataset?.missing_gps_records}</span>
            </div>
          </div>
        </Card>
      </div>

      {/* Department Management & CSV Import */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Department Management" action={<Building2 className="w-4 h-4 text-cyan-400" />}>
          <div className="space-y-3 text-xs">
            <div className="max-h-56 overflow-y-auto divide-y divide-slate-800/70">
              {departments.map((d) => (
                <div key={d.id} className="py-2 flex justify-between items-center">
                  <div>
                    <div className="font-medium text-slate-200">{d.name} <span className="text-cyan-400 font-mono">({d.code})</span></div>
                    <div className="text-slate-400 text-[11px]">{d.head_officer || 'Officer unassigned'} · SLA {d.sla_days}d</div>
                  </div>
                </div>
              ))}
            </div>
            <form onSubmit={handleAddDepartment} className="pt-3 border-t border-slate-800 grid grid-cols-2 gap-2">
              <input
                required
                placeholder="Code (e.g. PARKS)"
                value={deptForm.code}
                onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })}
                className="px-2.5 py-1.5 rounded bg-[#070b14] border border-slate-700 text-white"
              />
              <input
                required
                placeholder="Department Name"
                value={deptForm.name}
                onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })}
                className="px-2.5 py-1.5 rounded bg-[#070b14] border border-slate-700 text-white"
              />
              <input
                placeholder="Head Officer"
                value={deptForm.head_officer}
                onChange={(e) => setDeptForm({ ...deptForm, head_officer: e.target.value })}
                className="px-2.5 py-1.5 rounded bg-[#070b14] border border-slate-700 text-white"
              />
              <button type="submit" className="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold">
                Add Department (Admin)
              </button>
            </form>
          </div>
        </Card>

        <Card title="Dataset Upload & Role Access" subtitle="Admin-only idempotent CSV ingestion and RBAC user list">
          <div className="space-y-4 text-xs">
            <label className="flex items-center justify-center gap-2 p-4 rounded-xl border border-dashed border-slate-700 hover:border-cyan-500/50 cursor-pointer bg-[#090e1a]">
              <Upload className="w-4 h-4 text-cyan-400" />
              <span className="text-slate-300">Upload Additional Complaints CSV (Idempotent)</span>
              <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
            </label>

            <div>
              <div className="font-semibold text-slate-300 mb-2">Role-Based Accounts</div>
              {user?.role === 'admin' ? (
                <div className="space-y-1.5">
                  {users.map((u) => (
                    <div key={u.id} className="p-2 rounded bg-[#090e1a] border border-slate-800 flex justify-between items-center">
                      <div>
                        <div className="text-slate-200 font-medium">{u.full_name}</div>
                        <div className="text-slate-400 font-mono text-[11px]">{u.username}</div>
                      </div>
                      <StatusBadge value={u.role} />
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-slate-400">
                  Sign in with an administrator account (see credentials in <code className="text-cyan-300">README.md</code>) to inspect user accounts and upload datasets.
                </p>
              )}
            </div>
          </div>
        </Card>
      </div>

      {/* Audit Logs */}
      <Card title="System Audit Logs">
        <div className="overflow-x-auto max-h-64 overflow-y-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="pb-2 pr-3">Timestamp</th>
                <th className="pb-2 pr-3">Actor</th>
                <th className="pb-2 pr-3">Action</th>
                <th className="pb-2">Entity</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {auditLogs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2 pr-3 font-mono text-slate-400">{l.created_at?.slice(0, 19).replace('T', ' ')}</td>
                  <td className="py-2 pr-3 text-slate-200">{l.actor} ({l.actor_role})</td>
                  <td className="py-2 pr-3 font-mono text-cyan-300">{l.action}</td>
                  <td className="py-2 text-slate-300">{l.entity_type} {l.entity_id ? `· ${l.entity_id}` : ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
