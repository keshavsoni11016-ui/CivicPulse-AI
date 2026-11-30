import React, { useEffect, useState } from 'react';
import { Cpu, Layers, Play, SlidersHorizontal } from 'lucide-react';
import { api } from '../services/api';
import { Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge, useToast } from '../components/UIPrimitives';

export default function ClusteringLabPage() {
  const [clusters, setClusters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [running, setRunning] = useState(false);
  const [lastRun, setLastRun] = useState(null);
  const [weights, setWeights] = useState({
    weight_semantic: 0.4,
    weight_geo: 0.25,
    weight_temporal: 0.15,
    weight_cross_dept: 0.2,
    force_tfidf_fallback: false,
  });
  const { addToast } = useToast();

  const loadClusters = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getClusters();
      setClusters(res.clusters || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadClusters();
  }, []);

  const handleRunClustering = async () => {
    setRunning(true);
    try {
      const res = await api.runAnalysis(weights);
      setLastRun(res);
      addToast(
        `Clustering complete: ${res.clusters_detected} clusters + ${res.noise_complaints} noise records (${res.embedding_method}).`,
        'success'
      );
      await loadClusters();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setRunning(false);
    }
  };

  const realClusters = clusters.filter((c) => !c.is_noise_bucket);
  const noiseBucket = clusters.find((c) => c.is_noise_bucket);

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Clustering Lab"
        subtitle="Multi-signal complaint clustering combining semantic embeddings, geographic proximity, temporal decay, and cross-department co-occurrence (without ground_truth.csv)."
        actions={
          <button
            onClick={handleRunClustering}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-xs font-semibold text-white"
          >
            <Play className="w-4 h-4" />
            {running ? 'Running Pipeline...' : 'Run / Rerun Clustering'}
          </button>
        }
      />

      {/* Configurable Multi-Signal Weights */}
      <Card
        title="Multi-Signal Similarity Configuration"
        subtitle="Initial configurable starting weights (not universal constants). Missing GPS coordinates do not inflate confidence."
        action={<SlidersHorizontal className="w-4 h-4 text-cyan-400" />}
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 text-xs">
          {[
            ['weight_semantic', 'Semantic Similarity'],
            ['weight_geo', 'Geographic Proximity'],
            ['weight_temporal', 'Temporal Proximity'],
            ['weight_cross_dept', 'Cross-Dept Signal'],
          ].map(([key, label]) => (
            <div key={key} className="p-3 rounded-lg bg-[#090e1a] border border-slate-800">
              <div className="flex justify-between text-slate-300 mb-1.5">
                <span>{label}</span>
                <span className="font-mono text-cyan-400">{Math.round(weights[key] * 100)}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={weights[key]}
                onChange={(e) => setWeights({ ...weights, [key]: parseFloat(e.target.value) })}
                className="w-full accent-cyan-400"
              />
            </div>
          ))}
          <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800 flex flex-col justify-between">
            <label className="flex items-center gap-2 text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={weights.force_tfidf_fallback}
                onChange={(e) => setWeights({ ...weights, force_tfidf_fallback: e.target.checked })}
                className="rounded border-slate-600 accent-cyan-500"
              />
              <span>Force TF-IDF Fallback</span>
            </label>
            <span className="text-[11px] text-slate-400 mt-1">
              Deterministic offline mode without neural model download.
            </span>
          </div>
        </div>

        {lastRun && (
          <div className="mt-4 p-3 rounded-lg bg-cyan-950/30 border border-cyan-500/30 text-xs text-cyan-100 flex flex-wrap gap-4">
            <span>Method: <strong className="font-mono">{lastRun.clustering_method}</strong></span>
            <span>Embeddings: <strong className="font-mono">{lastRun.embedding_method}</strong></span>
            <span>Clusters: <strong>{lastRun.clusters_detected}</strong></span>
            <span>Unclustered Noise: <strong>{lastRun.noise_complaints}</strong></span>
          </div>
        )}
      </Card>

      {error && <ErrorBanner message={error} onRetry={loadClusters} />}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : clusters.length === 0 ? (
        <EmptyState
          icon={Cpu}
          title="No clusters generated yet"
          description="Click 'Run / Rerun Clustering' to embed complaints and compute multi-signal clusters."
        />
      ) : (
        <div className="space-y-4">
          {noiseBucket && (
            <div className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="text-xs font-mono text-slate-400">{noiseBucket.cluster_code}</div>
                <div className="text-sm font-semibold text-slate-200">{noiseBucket.title}</div>
                <p className="text-xs text-slate-400 mt-0.5">{noiseBucket.summary}</p>
              </div>
              <div className="text-right shrink-0">
                <div className="text-xl font-bold text-slate-200 tabular-nums">{noiseBucket.complaint_count}</div>
                <div className="text-[11px] text-slate-400">isolated records</div>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {realClusters.map((clu) => (
              <Card
                key={clu.cluster_code}
                title={`${clu.cluster_code} · ${clu.title}`}
                subtitle={`${clu.dominant_category} · Method: ${clu.embedding_method}`}
                action={
                  <div className="flex items-center gap-1.5">
                    {clu.is_cross_department && <StatusBadge value="Cross-Dept" />}
                    <span className="px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 text-xs font-mono">
                      {clu.complaint_count} cases
                    </span>
                  </div>
                }
              >
                <p className="text-xs text-slate-300 mb-3">{clu.summary}</p>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs mb-4">
                  <div className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800">
                    <div className="text-slate-400 text-[11px]">Avg Semantic Sim</div>
                    <div className="text-slate-100 font-mono font-semibold mt-0.5">{clu.avg_semantic_similarity}</div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800">
                    <div className="text-slate-400 text-[11px]">Recurrence Rate</div>
                    <div className="text-slate-100 font-mono font-semibold mt-0.5">{clu.recurrence_frequency}/wk</div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800 col-span-2 sm:col-span-1">
                    <div className="text-slate-400 text-[11px]">Wards Affected</div>
                    <div className="text-slate-100 font-medium mt-0.5 truncate">{(clu.affected_wards || []).join(', ')}</div>
                  </div>
                </div>

                <div className="text-[11px] text-slate-400 mb-2">
                  Departments: <span className="text-slate-200">{(clu.departments_involved || []).join(' • ')}</span>
                  {clu.time_range_start && (
                    <>
                      {' '}· Window: <span className="text-slate-300">{clu.time_range_start.slice(0, 10)} → {clu.time_range_end?.slice(0, 10)}</span>
                    </>
                  )}
                </div>

                <div className="space-y-1.5 mt-3">
                  <div className="text-[11px] font-semibold text-slate-300 flex items-center gap-1.5">
                    <Layers className="w-3.5 h-3.5 text-cyan-400" />
                    Representative Complaints
                  </div>
                  {(clu.representative_complaints || []).map((rep) => (
                    <div key={rep.complaint_id} className="p-2 rounded bg-[#090e1a] border border-slate-800/80 text-xs">
                      <div className="flex justify-between text-[11px]">
                        <span className="font-mono text-cyan-400">{rep.complaint_id}</span>
                        <span className="text-slate-400">{rep.department}</span>
                      </div>
                      <p className="text-slate-300 mt-0.5">{rep.description}</p>
                    </div>
                  ))}
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
