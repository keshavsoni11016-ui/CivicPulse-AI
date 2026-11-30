import React, { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle, GitBranch, Network } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge, useToast } from '../components/UIPrimitives';

const NODE_COLORS = {
  hypothesis: { fill: '#0891b2', stroke: '#22d3ee', text: '#ecfeff' },
  infrastructure_issue: { fill: '#7c3aed', stroke: '#a78bfa', text: '#f5f3ff' },
  cluster: { fill: '#1d4ed8', stroke: '#60a5fa', text: '#eff6ff' },
  department: { fill: '#0f766e', stroke: '#2dd4bf', text: '#f0fdfa' },
  complaint: { fill: '#1e293b', stroke: '#64748b', text: '#e2e8f0' },
};

function NetworkGraphSvg({ graphPayload }) {
  const [hoveredEdge, setHoveredEdge] = useState(null);

  const layout = useMemo(() => {
    if (!graphPayload?.nodes?.length) return null;
    const cols = { complaint: 90, department: 280, cluster: 470, infrastructure_issue: 660, hypothesis: 840 };
    const grouped = {};
    graphPayload.nodes.forEach((n) => {
      grouped[n.node_type] = grouped[n.node_type] || [];
      grouped[n.node_type].push(n);
    });

    const positioned = {};
    const height = 430;
    Object.entries(grouped).forEach(([type, list]) => {
      const step = height / (list.length + 1);
      list.forEach((node, idx) => {
        positioned[node.id] = {
          ...node,
          x: cols[type] || 450,
          y: step * (idx + 1),
        };
      });
    });
    return { nodes: Object.values(positioned), byId: positioned, edges: graphPayload.edges || [] };
  }, [graphPayload]);

  if (!layout) return <EmptyState icon={Network} title="No NetworkX graph available" />;

  return (
    <div className="space-y-2">
      <div className="overflow-x-auto bg-[#070b14] border border-slate-800 rounded-xl p-2">
        <svg viewBox="0 0 940 440" className="w-full min-w-[720px] h-[360px]">
          <defs>
            <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
              <path d="M0,0 L0,6 L7,3 z" fill="#475569" />
            </marker>
          </defs>
          {layout.edges.map((edge, idx) => {
            const s = layout.byId[edge.source];
            const t = layout.byId[edge.target];
            if (!s || !t) return null;
            const isHovered = hoveredEdge === idx;
            return (
              <g
                key={idx}
                onMouseEnter={() => setHoveredEdge(idx)}
                onMouseLeave={() => setHoveredEdge(null)}
                className="cursor-pointer"
              >
                <line
                  x1={s.x}
                  y1={s.y}
                  x2={t.x}
                  y2={t.y}
                  stroke={isHovered ? '#22d3ee' : '#334155'}
                  strokeWidth={isHovered ? 2.5 : 1.4}
                  markerEnd="url(#arrow)"
                />
              </g>
            );
          })}
          {layout.nodes.map((node) => {
            const palette = NODE_COLORS[node.node_type] || NODE_COLORS.complaint;
            return (
              <g key={node.id} transform={`translate(${node.x}, ${node.y})`}>
                <rect
                  x={-72}
                  y={-18}
                  width={144}
                  height={36}
                  rx={8}
                  fill={palette.fill}
                  stroke={palette.stroke}
                  strokeWidth={1.3}
                />
                <text
                  x={0}
                  y={-2}
                  textAnchor="middle"
                  fill={palette.text}
                  fontSize="9"
                  fontWeight="600"
                >
                  {node.node_type.replace('_', ' ').toUpperCase()}
                </text>
                <text
                  x={0}
                  y={10}
                  textAnchor="middle"
                  fill={palette.text}
                  fontSize="9"
                >
                  {(node.label || node.id).slice(0, 22)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="text-xs text-slate-400 min-h-[20px]">
        {hoveredEdge !== null && layout.edges[hoveredEdge] ? (
          <span className="text-cyan-300">
            Edge Reason [{layout.edges[hoveredEdge].relation}]: {layout.edges[hoveredEdge].reason}
          </span>
        ) : (
          <span>Hover over any graph edge to inspect the explainable relationship reason ({graphPayload.stats?.node_count} nodes, {graphPayload.stats?.edge_count} edges).</span>
        )}
      </div>
    </div>
  );
}

export default function RootCauseExplorerPage() {
  const [searchParams] = useSearchParams();
  const [hypotheses, setHypotheses] = useState([]);
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const { user, setLoginModalOpen } = useAuth();
  const { addToast } = useToast();

  const loadList = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getRootCauses();
      const items = res.items || [];
      setHypotheses(items);
      const focusCode = searchParams.get('focus');
      const target = (focusCode && items.find((i) => i.hypothesis_code === focusCode)) || items[0];
      if (target) {
        setSelected(target.hypothesis_code);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadList();
  }, []);

  useEffect(() => {
    if (!selected) return;
    api.getRootCauseDetail(selected).then(setDetail).catch((err) => addToast(err.message, 'error'));
  }, [selected]);

  const handleVerify = async () => {
    if (!user) {
      setLoginModalOpen(true);
      return;
    }
    try {
      await api.verifyRootCause(selected, 'Verified for Action');
      addToast(`Hypothesis ${selected} marked Verified for Action.`, 'success');
      await loadList();
      const updated = await api.getRootCauseDetail(selected);
      setDetail(updated);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Root Cause Intelligence Explorer"
        subtitle="Explainable NetworkX infrastructure dependency graphs and multi-signal hypotheses requiring human field verification."
      />

      <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/25 flex items-start gap-3 text-xs text-amber-200">
        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          Statistical and rule-based correlations are presented strictly as <strong>hypotheses</strong>, never confirmed causation. Field engineering verification is mandatory before dispatching irreversible works.
        </span>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadList} />}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : hypotheses.length === 0 ? (
        <EmptyState icon={GitBranch} title="No root-cause hypotheses generated yet" description="Run the AI Clustering Lab pipeline first." />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <div className="space-y-3">
            {hypotheses.map((h) => (
              <button
                key={h.hypothesis_code}
                onClick={() => setSelected(h.hypothesis_code)}
                className={`w-full text-left p-4 rounded-xl border transition-colors ${
                  selected === h.hypothesis_code
                    ? 'bg-cyan-950/30 border-cyan-500/50'
                    : 'bg-[#0e1525] border-slate-800 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-mono text-cyan-400">{h.hypothesis_code}</span>
                  <StatusBadge value={h.confidence_label} />
                </div>
                <div className="text-sm font-medium text-white mt-1.5">{h.title}</div>
                <div className="flex items-center justify-between text-[11px] text-slate-400 mt-2">
                  <span>{(h.related_departments || []).length} dept(s)</span>
                  <span className="tabular-nums">Conf: {Math.round(h.confidence_score * 100)}%</span>
                </div>
              </button>
            ))}
          </div>

          <div className="xl:col-span-2 space-y-6">
            {detail && (
              <>
                <Card
                  title={`${detail.hypothesis_code}: ${detail.title}`}
                  subtitle={detail.infrastructure_domain}
                  action={
                    <div className="flex items-center gap-2">
                      <StatusBadge value={detail.verification_status} />
                      <button
                        onClick={handleVerify}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600/80 hover:bg-emerald-500 text-xs font-semibold text-white"
                      >
                        <CheckCircle className="w-3.5 h-3.5" />
                        Verify Hypothesis
                      </button>
                    </div>
                  }
                >
                  <p className="text-sm text-slate-200 leading-relaxed mb-4">{detail.description}</p>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                    <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
                      <div className="font-semibold text-cyan-300 mb-1">Geographic Evidence</div>
                      <p className="text-slate-300">{detail.geographic_evidence}</p>
                    </div>
                    <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
                      <div className="font-semibold text-cyan-300 mb-1">Temporal Evidence</div>
                      <p className="text-slate-300">{detail.temporal_evidence}</p>
                    </div>
                    <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
                      <div className="font-semibold text-emerald-300 mb-1.5">Supporting Signals</div>
                      <ul className="list-disc pl-4 space-y-1 text-slate-300">
                        {(detail.supporting_signals || []).map((s, idx) => <li key={idx}>{s}</li>)}
                      </ul>
                    </div>
                    <div className="p-3 rounded-lg bg-amber-950/20 border border-amber-500/25">
                      <div className="font-semibold text-amber-300 mb-1.5">Contradictory / Missing Evidence</div>
                      <ul className="list-disc pl-4 space-y-1 text-amber-100/90">
                        {(detail.contradictory_or_missing_evidence || []).map((c, idx) => <li key={idx}>{c}</li>)}
                      </ul>
                    </div>
                  </div>
                  <div className="mt-4 p-3 rounded-lg bg-cyan-950/25 border border-cyan-500/30 text-xs">
                    <span className="font-semibold text-cyan-300">Suggested Investigation: </span>
                    <span className="text-slate-200">{detail.suggested_investigation}</span>
                  </div>
                </Card>

                <Card title="Interactive NetworkX Relationship Graph" subtitle="Complaints → Departments → Cluster → Infrastructure Issue → Hypothesis">
                  <NetworkGraphSvg graphPayload={detail.graph_payload} />
                </Card>

                <Card title={`Supporting Evidence Records (${detail.supporting_complaints?.length || 0} sampled)`}>
                  <div className="overflow-x-auto max-h-64 overflow-y-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-800 text-slate-400">
                        <tr>
                          <th className="pb-2 pr-3">Complaint ID</th>
                          <th className="pb-2 pr-3">Department</th>
                          <th className="pb-2 pr-3">Ward</th>
                          <th className="pb-2">Description</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/60">
                        {(detail.supporting_complaints || []).map((c) => (
                          <tr key={c.complaint_id}>
                            <td className="py-2 pr-3 font-mono text-cyan-300">{c.complaint_id}</td>
                            <td className="py-2 pr-3 text-slate-200">{c.department}</td>
                            <td className="py-2 pr-3 text-slate-400">{c.ward}</td>
                            <td className="py-2 text-slate-300">{c.description}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Card>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
