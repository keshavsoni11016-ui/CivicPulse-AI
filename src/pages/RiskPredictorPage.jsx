import React, { useEffect, useState } from 'react';
import { Info, ShieldAlert } from 'lucide-react';
import { api } from '../services/api';
import { Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge } from '../components/UIPrimitives';

export default function RiskPredictorPage() {
  const [data, setData] = useState(null);
  const [filterLevel, setFilterLevel] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadRisks = async (lvl = filterLevel) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getRisks(lvl);
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRisks(filterLevel);
  }, [filterLevel]);

  const summary = data?.summary || { high: 0, medium: 0, low: 0, insufficient_evidence: 0 };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Repeat Complaint Risk Predictor"
        subtitle="Explainable heuristic recurrence-risk scoring by ward and locality."
      />

      <div className="p-3.5 rounded-xl bg-cyan-950/30 border border-cyan-500/30 flex items-start gap-2.5 text-xs text-cyan-100">
        <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
        <span>
          <strong>Methodology Note:</strong> Scores (0–100) are explainable operational heuristics computed from frequency, complaint intervals, unresolved backlog, and cross-department overlap—<strong>not</strong> scientifically validated probabilities. Zones with fewer than 3 historical records display <em>Insufficient Evidence</em>.
        </span>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
        {[
          ['High Risk Zones', summary.high, 'text-rose-400', 'High'],
          ['Medium Risk Zones', summary.medium, 'text-amber-400', 'Medium'],
          ['Low Risk Zones', summary.low, 'text-emerald-400', 'Low'],
          ['Insufficient Evidence', summary.insufficient_evidence, 'text-slate-400', 'Insufficient Evidence'],
        ].map(([label, val, color, key]) => (
          <button
            key={key}
            onClick={() => setFilterLevel(filterLevel === key ? '' : key)}
            className={`text-left p-4 rounded-xl border transition-colors ${
              filterLevel === key ? 'bg-cyan-950/30 border-cyan-500/50' : 'bg-[#0e1525] border-slate-800 hover:border-slate-700'
            }`}
          >
            <div className="text-slate-400">{label}</div>
            <div className={`text-2xl font-bold mt-1.5 tabular-nums ${color}`}>{val}</div>
          </button>
        ))}
      </div>

      {error && <ErrorBanner message={error} onRetry={() => loadRisks(filterLevel)} />}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : !data?.items?.length ? (
        <EmptyState
          icon={ShieldAlert}
          title="No risk assessments computed yet"
          description="Run the AI pipeline from the Dashboard or Clustering Lab to evaluate ward recurrence risk."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {data.items.map((item) => (
            <Card
              key={item.id}
              title={`${item.ward} — ${item.locality || 'General Area'}`}
              subtitle={item.department}
              action={
                <div className="flex items-center gap-2">
                  <StatusBadge value={item.risk_level} />
                  {item.heuristic_score !== null && (
                    <span className="font-mono text-sm font-bold text-white tabular-nums">
                      {item.heuristic_score}/100
                    </span>
                  )}
                </div>
              }
            >
              <div className="grid grid-cols-3 gap-2 text-xs mb-4">
                <div className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800">
                  <div className="text-slate-400 text-[11px]">Complaints</div>
                  <div className="text-slate-100 font-semibold tabular-nums">{item.complaint_frequency}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800">
                  <div className="text-slate-400 text-[11px]">Mean Interval</div>
                  <div className="text-slate-100 font-semibold tabular-nums">
                    {item.mean_interval_days !== null ? `${item.mean_interval_days}d` : 'N/A'}
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800">
                  <div className="text-slate-400 text-[11px]">Unresolved</div>
                  <div className="text-slate-100 font-semibold tabular-nums">{item.unresolved_count}</div>
                </div>
              </div>

              <div className="space-y-2 text-xs">
                <div className="font-semibold text-slate-300">Contributing Factors</div>
                {(item.contributing_factors || []).map((f, idx) => (
                  <div key={idx} className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800/80 flex items-start justify-between gap-3">
                    <div>
                      <div className="text-slate-200 font-medium">{f.factor}</div>
                      <div className="text-slate-400 text-[11px] mt-0.5">{f.detail}</div>
                    </div>
                    <span className="font-mono text-cyan-300 shrink-0">{f.impact}</span>
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
