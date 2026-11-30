import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, MessageSquarePlus } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge, useToast } from '../components/UIPrimitives';

export default function ResolutionVerificationPage() {
  const [interventions, setInterventions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [feedbackOpenFor, setFeedbackOpenFor] = useState(null);
  const [fbForm, setFbForm] = useState({ rating: 4, comment: '', issue_resolved_confirmed: true });
  const { user, setLoginModalOpen } = useAuth();
  const { addToast } = useToast();

  const loadInterventions = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getInterventions();
      setInterventions(res.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInterventions();
  }, []);

  const handleVerify = async (inv, nextStatus) => {
    if (!user) {
      setLoginModalOpen(true);
      return;
    }
    try {
      await api.verifyIntervention(inv.id, {
        status: nextStatus,
        verification_notes: `Post-intervention verification set to ${nextStatus} by ${user.username}.`,
      });
      addToast(`Intervention ${inv.intervention_code} marked as ${nextStatus}.`, 'success');
      await loadInterventions();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleFeedbackSubmit = async (e, inv) => {
    e.preventDefault();
    try {
      await api.submitFeedback({
        intervention_id: inv.id,
        ward: inv.ward,
        rating: Number(fbForm.rating),
        comment: fbForm.comment,
        issue_resolved_confirmed: fbForm.issue_resolved_confirmed,
      });
      addToast('Citizen verification feedback recorded.', 'success');
      setFeedbackOpenFor(null);
      setFbForm({ rating: 4, comment: '', issue_resolved_confirmed: true });
      await loadInterventions();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Resolution Verification & Recurrence Monitoring"
        subtitle="Post-intervention monitoring tracks complaints before vs. after repair. Closing a work order does NOT automatically declare an intervention successful."
      />

      {error && <ErrorBanner message={error} onRetry={loadInterventions} />}

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : interventions.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No active post-intervention monitors yet"
          description="Approve a recommendation and dispatch a work order in Preventive Action Center to initiate post-intervention recurrence tracking."
        />
      ) : (
        <div className="space-y-5">
          {interventions.map((inv) => (
            <Card
              key={inv.id}
              title={`${inv.intervention_code} · ${inv.ward}`}
              subtitle={`${inv.intervention_type} · Work Order: ${inv.work_order_code || 'N/A'} (${inv.work_order_status || 'N/A'})`}
              action={
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge value={inv.status} />
                  {inv.unresolved_root_cause_flagged && <StatusBadge value="Unresolved Root Cause" />}
                </div>
              }
            >
              <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs mb-4">
                <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
                  <div className="text-slate-400">Monitoring Window</div>
                  <div className="text-base font-bold text-white mt-0.5">{inv.monitoring_window_days} days</div>
                </div>
                <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
                  <div className="text-slate-400">Complaints Before</div>
                  <div className="text-base font-bold text-cyan-300 mt-0.5 tabular-nums">{inv.complaints_before_count}</div>
                </div>
                <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
                  <div className="text-slate-400">Complaints After</div>
                  <div className="text-base font-bold text-rose-300 mt-0.5 tabular-nums">{inv.complaints_after_count}</div>
                </div>
                <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
                  <div className="text-slate-400">Recurrence Detected</div>
                  <div className="text-base font-bold mt-0.5">
                    {inv.recurrence_detected ? (
                      <span className="text-rose-400">Yes — Flagged</span>
                    ) : (
                      <span className="text-emerald-400">None Yet</span>
                    )}
                  </div>
                </div>
              </div>

              {inv.recurrence_detected && (
                <div className="mb-4 p-3 rounded-lg bg-rose-950/30 border border-rose-500/30 flex items-center gap-2 text-xs text-rose-200">
                  <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
                  <span>
                    Subsequent complaints or reopened tickets remain active in {inv.ward}; root-cause hypothesis{' '}
                    <strong>{inv.hypothesis_code || 'linked'}</strong> is flagged as unresolved until field verification confirms stabilization.
                  </span>
                </div>
              )}

              {inv.verification_notes && <p className="text-xs text-slate-300 mb-3">{inv.verification_notes}</p>}

              <div className="flex flex-wrap gap-2 text-xs mb-4">
                <button
                  onClick={() => handleVerify(inv, 'Verified Effective')}
                  className="px-3 py-1.5 rounded-lg bg-emerald-600/80 hover:bg-emerald-500 text-white font-medium"
                >
                  Verify Effective
                </button>
                <button
                  onClick={() => handleVerify(inv, 'Recurrence Detected')}
                  className="px-3 py-1.5 rounded-lg bg-rose-600/80 hover:bg-rose-500 text-white font-medium"
                >
                  Flag Recurrence
                </button>
                <button
                  onClick={() => handleVerify(inv, 'Unresolved Root Cause')}
                  className="px-3 py-1.5 rounded-lg bg-amber-600/80 hover:bg-amber-500 text-white font-medium"
                >
                  Flag Unresolved Root Cause
                </button>
                <button
                  onClick={() => setFeedbackOpenFor(feedbackOpenFor === inv.id ? null : inv.id)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
                >
                  <MessageSquarePlus className="w-3.5 h-3.5" />
                  Log Citizen Feedback
                </button>
              </div>

              {feedbackOpenFor === inv.id && (
                <form onSubmit={(e) => handleFeedbackSubmit(e, inv)} className="p-3 rounded-lg bg-[#090e1a] border border-slate-800 mb-4 grid grid-cols-1 sm:grid-cols-4 gap-2 text-xs">
                  <select
                    value={fbForm.rating}
                    onChange={(e) => setFbForm({ ...fbForm, rating: e.target.value })}
                    className="px-3 py-2 rounded bg-[#070b14] border border-slate-700 text-white"
                  >
                    {[5, 4, 3, 2, 1].map((r) => <option key={r} value={r}>Rating: {r}/5</option>)}
                  </select>
                  <input
                    required
                    placeholder="Citizen observation..."
                    value={fbForm.comment}
                    onChange={(e) => setFbForm({ ...fbForm, comment: e.target.value })}
                    className="sm:col-span-2 px-3 py-2 rounded bg-[#070b14] border border-slate-700 text-white"
                  />
                  <button type="submit" className="px-3 py-2 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold">
                    Save Feedback
                  </button>
                </form>
              )}

              {inv.citizen_feedback?.length > 0 && (
                <div className="space-y-1.5 text-xs">
                  <div className="font-semibold text-slate-300">Recent Citizen Feedback in {inv.ward}</div>
                  {inv.citizen_feedback.map((fb) => (
                    <div key={fb.id} className="p-2 rounded bg-[#090e1a] border border-slate-800/80 flex justify-between gap-2">
                      <span className="text-slate-300">
                        ★ {fb.rating}/5 — {fb.comment}
                      </span>
                      <span className="text-[11px] text-slate-500">{fb.is_synthetic ? 'Synthetic' : 'Verified'}</span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
