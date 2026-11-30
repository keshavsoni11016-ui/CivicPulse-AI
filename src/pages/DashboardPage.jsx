import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  FileWarning,
  Flame,
  GitBranch,
  Play,
  RefreshCw,
  Repeat,
  Wrench,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge, useToast } from '../components/UIPrimitives';

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [runningAi, setRunningAi] = useState(false);
  const { addToast } = useToast();

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getDashboardSummary();
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRunAnalysis = async () => {
    setRunningAi(true);
    try {
      const res = await api.runAnalysis({});
      addToast(
        `AI analysis complete: ${res.clusters_detected} clusters, ${res.hypotheses_generated} hypotheses (${res.embedding_method}).`,
        'success'
      );
      await loadData();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setRunningAi(false);
    }
  };

  if (loading) {
    return (
      <div>
        <PageHeader title="Executive Command Dashboard" subtitle="Loading live civic intelligence metrics..." />
        <LoadingSkeleton rows={6} />
      </div>
    );
  }

  if (error) {
    return (
      <div>
        <PageHeader title="Executive Command Dashboard" />
        <ErrorBanner message={error} onRetry={loadData} />
      </div>
    );
  }

  const kpis = data?.kpis || {};
  const kpiCards = [
    { label: 'Total Complaints', value: kpis.total_complaints, sub: `${kpis.synthetic_complaints || 0} synthetic demo`, icon: FileWarning, accent: 'text-cyan-400' },
    { label: 'Resolved Complaints', value: kpis.resolved_complaints, sub: 'Marked resolved', icon: CheckCircle2, accent: 'text-emerald-400' },
    { label: 'Pending Complaints', value: kpis.pending_complaints, sub: 'Open / In Progress / Escalated', icon: Clock, accent: 'text-amber-400' },
    { label: 'Recurring Complaints', value: kpis.recurring_complaints, sub: 'Reopened or Escalated', icon: Repeat, accent: 'text-rose-400' },
    { label: 'Detected AI Clusters', value: kpis.detected_ai_clusters, sub: 'Multi-signal density groups', icon: Cpu, accent: 'text-blue-400' },
    { label: 'Root-Cause Alerts', value: kpis.root_cause_alerts, sub: 'Hypotheses awaiting verification', icon: GitBranch, accent: 'text-cyan-300' },
    { label: 'High-Risk Hotspots', value: kpis.high_risk_hotspots, sub: 'Heuristic priority zones', icon: Flame, accent: 'text-orange-400' },
    { label: 'Preventive Interventions', value: kpis.preventive_interventions, sub: `${kpis.active_work_orders || 0} work orders`, icon: Wrench, accent: 'text-emerald-300' },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive Command Dashboard"
        subtitle="Real-time municipal grievance patterns, cross-department root-cause alerts, and preventive interventions."
        actions={
          <>
            <button
              onClick={loadData}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-200"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh
            </button>
            <button
              onClick={handleRunAnalysis}
              disabled={runningAi}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-xs font-semibold text-white"
            >
              <Play className="w-3.5 h-3.5" />
              {runningAi ? 'Running AI Engine...' : 'Run AI Analysis'}
            </button>
          </>
        }
      />

      {/* 8 KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {kpiCards.map(({ label, value, sub, icon: Icon, accent }) => (
          <div key={label} className="bg-[#0e1525] border border-slate-800/80 rounded-xl p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>{label}</span>
              <Icon className={`w-4 h-4 ${accent}`} />
            </div>
            <div className="text-2xl font-bold text-white mt-2 tabular-nums">{value ?? 0}</div>
            <div className="text-[11px] text-slate-400 mt-1">{sub}</div>
          </div>
        ))}
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Complaint & Recurrence Trends Over Time" subtitle="Weekly complaint volume vs. reopened/escalated recurrence">
          {data?.trends_over_time?.length ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.trends_over_time}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="period" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }} />
                  <Area type="monotone" dataKey="total" name="Total Complaints" stroke="#22d3ee" fill="#22d3ee" fillOpacity={0.18} />
                  <Area type="monotone" dataKey="recurring" name="Recurring / Escalated" stroke="#f43f5e" fill="#f43f5e" fillOpacity={0.22} />
                  <Area type="monotone" dataKey="resolved" name="Resolved" stroke="#10b981" fill="#10b981" fillOpacity={0.12} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState title="No trend data available" description="Import complaints to view weekly volume trends." />
          )}
        </Card>

        <Card title="Department-Wise Complaint Distribution" subtitle="Grievance load across municipal service departments">
          {data?.department_distribution?.length ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.department_distribution} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                  <YAxis type="category" dataKey="department" stroke="#cbd5e1" fontSize={11} width={145} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }} />
                  <Bar dataKey="count" name="Complaints" fill="#3b82f6" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState title="No department data" />
          )}
        </Card>
      </div>

      {/* Ward distribution + Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card title="Ward-Wise Complaint Distribution" subtitle="Concentration across municipal wards" className="lg:col-span-1">
          {data?.ward_distribution?.length ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.ward_distribution.slice(0, 8)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="ward" stroke="#94a3b8" fontSize={10} tickFormatter={(v) => v.split(' - ')[0]} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }} />
                  <Bar dataKey="count" name="Complaints" fill="#06b6d4" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState title="No ward distribution available" />
          )}
        </Card>

        <Card
          title="Recent Root-Cause Alerts"
          subtitle="Hypotheses requiring human verification"
          action={<Link to="/root-causes" className="text-xs text-cyan-400 hover:text-cyan-300">Explore all →</Link>}
          className="lg:col-span-2"
        >
          {data?.recent_root_cause_alerts?.length ? (
            <div className="space-y-3">
              {data.recent_root_cause_alerts.map((h) => (
                <Link
                  key={h.id}
                  to={`/root-causes?focus=${h.hypothesis_code}`}
                  className="block p-3.5 rounded-lg bg-[#090e1a] border border-slate-800 hover:border-cyan-500/40 transition-colors"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono text-cyan-400">{h.hypothesis_code}</span>
                      <StatusBadge value={h.confidence_label} />
                      <StatusBadge value={h.verification_status} />
                    </div>
                    <span className="text-xs text-slate-400 tabular-nums">
                      Confidence: {Math.round(h.confidence_score * 100)}% · {h.supporting_count} cases
                    </span>
                  </div>
                  <p className="text-sm text-slate-100 font-medium mt-1.5">{h.title}</p>
                  <p className="text-xs text-slate-400 mt-1">
                    Departments: {(h.departments || []).join(', ')} · Wards: {(h.wards || []).join(', ')}
                  </p>
                </Link>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={AlertTriangle}
              title="No root-cause alerts generated yet"
              description="Click 'Run AI Analysis' above to detect cross-departmental clusters and generate hypotheses."
            />
          )}
        </Card>
      </div>

      {/* High Priority Issues & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card
          title="High-Priority Open Issues"
          action={<Link to="/complaints" className="text-xs text-cyan-400 hover:text-cyan-300">View queue →</Link>}
        >
          {data?.high_priority_issues?.length ? (
            <div className="divide-y divide-slate-800/80">
              {data.high_priority_issues.map((c) => (
                <div key={c.complaint_id} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono text-cyan-300">{c.complaint_id}</span>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge value={c.priority} />
                      <StatusBadge value={c.status} />
                    </div>
                  </div>
                  <p className="text-xs text-slate-200 mt-1 line-clamp-2">{c.description}</p>
                  <div className="text-[11px] text-slate-400 mt-1">
                    {c.department} · {c.ward}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="No critical/high unresolved issues" />
          )}
        </Card>

        <Card title="Recent System Activity" subtitle="Latest automated & officer audit events">
          {data?.recent_activity?.length ? (
            <div className="space-y-2.5">
              {data.recent_activity.map((ev) => (
                <div key={ev.id} className="flex items-start justify-between gap-3 p-2.5 rounded-lg bg-[#090e1a] border border-slate-800/70">
                  <div>
                    <div className="text-xs font-medium text-slate-200">{ev.action}</div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      Actor: {ev.actor} · {ev.entity_type} {ev.entity_id ? `(${ev.entity_id})` : ''}
                    </div>
                  </div>
                  <span className="text-[11px] text-slate-500 font-mono shrink-0">
                    {ev.created_at ? new Date(ev.created_at).toLocaleString() : ''}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="No audit activity recorded yet" />
          )}
        </Card>
      </div>
    </div>
  );
}
