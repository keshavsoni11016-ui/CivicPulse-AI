import React, { useEffect, useState } from 'react';
import { Check, PlusCircle, Wrench, XCircle } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge, useToast } from '../components/UIPrimitives';

export default function PreventiveActionPage() {
  const [recs, setRecs] = useState([]);
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [woFormOpen, setWoFormOpen] = useState(false);
  const [woForm, setWoForm] = useState({
    title: '',
    assigned_department: 'Roads & Highways',
    collaborating_departments: 'Water Supply',
    assigned_officer: 'Er. Rajesh Kulkarni',
    ward: 'Ward 01 - Shivaji Nagar',
    priority: 'High',
    notes: '',
  });
  const { user, setLoginModalOpen } = useAuth();
  const { addToast } = useToast();

  const loadAll = async () => {
    setLoading(true);
    setError('');
    try {
      const [recRes, woRes] = await Promise.all([api.getRecommendations(), api.getWorkOrders()]);
      setRecs(recRes.items || []);
      setOrders(woRes.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const ensureAuth = () => {
    if (!user) {
      setLoginModalOpen(true);
      addToast('Sign in as an officer or administrator to approve actions or manage work orders.', 'info');
      return false;
    }
    return true;
  };

  const handleApprove = async (rec) => {
    if (!ensureAuth()) return;
    try {
      const res = await api.approveRecommendation(rec.id, {
        notes: 'Approved after cross-department hypothesis review.',
        assigned_officer: 'Joint Taskforce Lead',
        create_work_order: true,
      });
      addToast(
        `Recommendation ${rec.recommendation_code} approved; Work Order ${res.work_order?.work_order_code || ''} dispatched.`,
        'success'
      );
      await loadAll();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleReject = async (rec) => {
    if (!ensureAuth()) return;
    try {
      await api.rejectRecommendation(rec.id, { notes: 'Rejected during administrative triage.' });
      addToast(`Recommendation ${rec.recommendation_code} rejected.`, 'info');
      await loadAll();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleUpdateOrderStatus = async (wo, nextStatus) => {
    if (!ensureAuth()) return;
    try {
      await api.patchWorkOrder(wo.id, {
        status: nextStatus,
        notes: `Status transitioned to ${nextStatus} via Preventive Action Center.`,
      });
      addToast(`Work Order ${wo.work_order_code} updated to ${nextStatus}.`, 'success');
      await loadAll();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleManualWorkOrder = async (e) => {
    e.preventDefault();
    if (!ensureAuth()) return;
    try {
      const collab = woForm.collaborating_departments
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.createWorkOrder({
        ...woForm,
        collaborating_departments: collab,
      });
      addToast(`Work order ${res.work_order_code} created.`, 'success');
      setWoFormOpen(false);
      setWoForm({ ...woForm, title: '', notes: '' });
      await loadAll();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Preventive Action Center"
        subtitle="Human-approved joint inspections, coordinated multi-department work orders, and audit trails."
        actions={
          <button
            onClick={() => setWoFormOpen(!woFormOpen)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white"
          >
            <PlusCircle className="w-4 h-4" />
            New Work Order
          </button>
        }
      />

      {woFormOpen && (
        <Card title="Create Coordinated Work Order">
          <form onSubmit={handleManualWorkOrder} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
            <input
              required
              placeholder="Work order title (e.g., Joint leak & road base inspection)"
              value={woForm.title}
              onChange={(e) => setWoForm({ ...woForm, title: e.target.value })}
              className="sm:col-span-2 px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
            />
            <input
              placeholder="Ward"
              value={woForm.ward}
              onChange={(e) => setWoForm({ ...woForm, ward: e.target.value })}
              className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
            />
            <input
              required
              placeholder="Lead Department"
              value={woForm.assigned_department}
              onChange={(e) => setWoForm({ ...woForm, assigned_department: e.target.value })}
              className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
            />
            <input
              placeholder="Collaborating Departments (comma-separated)"
              value={woForm.collaborating_departments}
              onChange={(e) => setWoForm({ ...woForm, collaborating_departments: e.target.value })}
              className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
            />
            <input
              placeholder="Assigned Officer"
              value={woForm.assigned_officer}
              onChange={(e) => setWoForm({ ...woForm, assigned_officer: e.target.value })}
              className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
            />
            <input
              placeholder="Operational Notes"
              value={woForm.notes}
              onChange={(e) => setWoForm({ ...woForm, notes: e.target.value })}
              className="sm:col-span-2 px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
            />
            <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">
              Create Work Order
            </button>
          </form>
        </Card>
      )}

      {error && <ErrorBanner message={error} onRetry={loadAll} />}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <Card title={`Recommended Preventive Actions (${recs.length})`} subtitle="Human verification required before dispatching work orders">
            {recs.length === 0 ? (
              <EmptyState icon={Wrench} title="No recommendations generated yet" description="Run AI analysis first." />
            ) : (
              <div className="space-y-3">
                {recs.map((rec) => (
                  <div key={rec.id} className="p-4 rounded-xl bg-[#090e1a] border border-slate-800 space-y-2.5 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-cyan-400">{rec.recommendation_code}</span>
                        <StatusBadge value={rec.priority} />
                        <StatusBadge value={rec.status} />
                      </div>
                      {rec.hypothesis_code && <span className="font-mono text-slate-400">Ref: {rec.hypothesis_code}</span>}
                    </div>
                    <div className="text-sm font-semibold text-white">{rec.title}</div>
                    <p className="text-slate-300 leading-relaxed">{rec.action_description}</p>
                    <div className="text-slate-400">
                      <strong className="text-slate-300">Joint Inspection:</strong> {rec.suggested_joint_inspection}
                    </div>
                    <div className="text-slate-400">
                      <strong className="text-slate-300">Departments:</strong> {(rec.departments_involved || []).join(' + ')}
                    </div>

                    {rec.status === 'Pending Review' && (
                      <div className="flex flex-wrap gap-2 pt-2">
                        <button
                          onClick={() => handleApprove(rec)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
                        >
                          <Check className="w-3.5 h-3.5" />
                          Approve &amp; Create Work Order
                        </button>
                        <button
                          onClick={() => handleReject(rec)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          Reject
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card title={`Active & Historical Work Orders (${orders.length})`} subtitle="Track field execution and audit history">
            {orders.length === 0 ? (
              <EmptyState title="No work orders dispatched yet" description="Approve a preventive recommendation or create a manual work order." />
            ) : (
              <div className="space-y-3">
                {orders.map((wo) => (
                  <div key={wo.id} className="p-4 rounded-xl bg-[#090e1a] border border-slate-800 space-y-2.5 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-cyan-300 font-semibold">{wo.work_order_code}</span>
                        <StatusBadge value={wo.status} />
                        <StatusBadge value={wo.priority} />
                      </div>
                      <span className="text-slate-400">{wo.ward || 'Citywide'}</span>
                    </div>
                    <div className="text-sm font-medium text-white">{wo.title}</div>
                    <div className="text-slate-400">
                      Lead: <span className="text-slate-200">{wo.assigned_department}</span>
                      {wo.collaborating_departments?.length > 0 && ` · Support: ${wo.collaborating_departments.join(', ')}`}
                      {wo.assigned_officer && ` · Officer: ${wo.assigned_officer}`}
                    </div>
                    {wo.notes && <p className="text-slate-300">{wo.notes}</p>}

                    <div className="flex flex-wrap gap-2 pt-1">
                      {wo.status !== 'In Progress' && wo.status !== 'Completed' && (
                        <button
                          onClick={() => handleUpdateOrderStatus(wo, 'In Progress')}
                          className="px-3 py-1.5 rounded-lg bg-blue-600/80 hover:bg-blue-500 text-white font-medium"
                        >
                          Mark In Progress
                        </button>
                      )}
                      {wo.status !== 'Completed' && (
                        <button
                          onClick={() => handleUpdateOrderStatus(wo, 'Completed')}
                          className="px-3 py-1.5 rounded-lg bg-emerald-600/80 hover:bg-emerald-500 text-white font-medium"
                        >
                          Mark Completed
                        </button>
                      )}
                    </div>

                    {wo.audit_history?.length > 0 && (
                      <div className="pt-2 border-t border-slate-800/80 space-y-1 text-[11px] text-slate-400">
                        {wo.audit_history.slice(-3).map((ev, i) => (
                          <div key={i}>
                            <span className="text-slate-500">{ev.timestamp?.slice(0, 16)}</span> — {ev.actor}: {ev.event}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
