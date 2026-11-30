import React, { useEffect, useState } from 'react';
import { Download, Info, Printer } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { Card, ErrorBanner, LoadingSkeleton, PageHeader } from '../components/UIPrimitives';

export default function ReportsEvaluationPage() {
  const [analytics, setAnalytics] = useState(null);
  const [evaluation, setEvaluation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadReports = async () => {
    setLoading(true);
    setError('');
    try {
      const [anRes, evRes] = await Promise.all([api.getReportAnalytics(), api.getEvaluation()]);
      setAnalytics(anRes);
      setEvaluation(evRes);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports();
  }, []);

  if (loading) {
    return (
      <div>
        <PageHeader title="Reports & Model Evaluation" />
        <LoadingSkeleton rows={5} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports & Model Evaluation"
        subtitle="Department performance, ward recurrence reports, CSV export, and clustering evaluation against ground_truth.csv."
        actions={
          <>
            <a
              href={api.getExportCsvUrl()}
              download="civicpulse_intelligence_report.csv"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white no-print"
            >
              <Download className="w-4 h-4" />
              Export CSV Report
            </a>
            <button
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-200 no-print"
            >
              <Printer className="w-4 h-4" />
              Print View
            </button>
          </>
        }
      />

      {error && <ErrorBanner message={error} onRetry={loadReports} />}

      {/* Ground Truth Evaluation */}
      <Card
        title="Clustering Benchmark vs. Synthetic Reference Labels (ground_truth.csv)"
        subtitle="Evaluated post-hoc only; ground_truth.csv is never exposed to the clustering algorithm."
      >
        {evaluation?.available ? (
          <div className="space-y-4">
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
              {[
                ['Adjusted Rand Index (ARI)', evaluation.metrics.adjusted_rand_index],
                ['Normalized Mutual Info (NMI)', evaluation.metrics.normalized_mutual_info],
                ['Homogeneity', evaluation.metrics.homogeneity],
                ['Completeness', evaluation.metrics.completeness],
                ['Non-Noise ARI', evaluation.metrics.non_noise_adjusted_rand_index ?? 'N/A'],
              ].map(([label, val]) => (
                <div key={label} className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
                  <div className="text-slate-400 text-[11px]">{label}</div>
                  <div className="text-xl font-bold text-cyan-300 font-mono mt-1 tabular-nums">{val}</div>
                </div>
              ))}
            </div>
            <div className="text-xs text-slate-400 flex flex-wrap gap-4">
              <span>Evaluated records: <strong className="text-slate-200">{evaluation.evaluated_records}</strong></span>
              <span>True clusters: <strong className="text-slate-200">{evaluation.true_cluster_count}</strong></span>
              <span>Predicted clusters: <strong className="text-slate-200">{evaluation.predicted_cluster_count}</strong></span>
              <span>Predicted noise: <strong className="text-slate-200">{evaluation.predicted_noise_count}</strong></span>
            </div>
            <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/25 flex items-start gap-2 text-xs text-amber-200">
              <Info className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
              <span>{evaluation.disclaimer}</span>
            </div>
          </div>
        ) : (
          <div className="text-xs text-slate-400">
            {evaluation?.reason || 'Run AI Clustering first to evaluate cluster assignments against synthetic ground_truth.csv.'}
          </div>
        )}
      </Card>

      {/* Department Performance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Department Performance & Recurrence">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="pb-2 pr-3">Department</th>
                  <th className="pb-2 pr-3">Total</th>
                  <th className="pb-2 pr-3">Resolution %</th>
                  <th className="pb-2 pr-3">Reopened/Esc</th>
                  <th className="pb-2">Avg Days</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(analytics?.department_performance || []).map((d) => (
                  <tr key={d.department}>
                    <td className="py-2.5 pr-3 font-medium text-slate-200">{d.department}</td>
                    <td className="py-2.5 pr-3 tabular-nums">{d.total}</td>
                    <td className="py-2.5 pr-3 tabular-nums text-emerald-300">{d.resolution_rate_pct}%</td>
                    <td className="py-2.5 pr-3 tabular-nums text-rose-300">{d.reopened_or_escalated}</td>
                    <td className="py-2.5 tabular-nums text-slate-300">{d.avg_resolution_days ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Ward Recurrence Distribution">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(analytics?.ward_summary || []).slice(0, 10)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="ward" stroke="#94a3b8" fontSize={10} tickFormatter={(v) => v.split(' - ')[0]} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }} />
                <Bar dataKey="total" name="Total Complaints" fill="#3b82f6" />
                <Bar dataKey="reopened_or_escalated" name="Reopened / Escalated" fill="#f43f5e" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  );
}
