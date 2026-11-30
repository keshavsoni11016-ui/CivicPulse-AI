import React, { useEffect, useState } from 'react';
import { FilePlus2, Search, X } from 'lucide-react';
import { api } from '../services/api';
import { Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge, useToast } from '../components/UIPrimitives';

export default function ComplaintsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filters, setFilters] = useState({
    search: '',
    department: '',
    ward: '',
    category: '',
    status: '',
    date_from: '',
    date_to: '',
    page: 1,
    page_size: 20,
  });
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    department_name: 'Roads & Highways',
    category: 'Pothole & Surface Cave-In',
    ward: 'Ward 01 - Shivaji Nagar',
    locality: 'JM Road',
    latitude: '',
    longitude: '',
    description: '',
    priority: 'High',
    status: 'Open',
  });
  const [submitting, setSubmitting] = useState(false);
  const { addToast } = useToast();

  const loadComplaints = async (activeFilters = filters) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getComplaints(activeFilters);
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadComplaints(filters);
  }, [filters.page, filters.department, filters.ward, filters.category, filters.status, filters.date_from, filters.date_to]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const next = { ...filters, page: 1 };
    setFilters(next);
    loadComplaints(next);
  };

  const openDetail = async (complaintId) => {
    setDetailLoading(true);
    try {
      const res = await api.getComplaintDetail(complaintId);
      setSelectedDetail(res);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setDetailLoading(false);
    }
  };

  const handleCreateSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        latitude: form.latitude !== '' ? parseFloat(form.latitude) : null,
        longitude: form.longitude !== '' ? parseFloat(form.longitude) : null,
        is_synthetic: false,
      };
      const created = await api.createComplaint(payload);
      addToast(`Complaint ${created.complaint_id} saved to database and ready for AI analysis.`, 'success');
      setCreateOpen(false);
      setForm({ ...form, description: '', latitude: '', longitude: '' });
      await loadComplaints({ ...filters, page: 1 });
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const facets = data?.facets || { departments: [], wards: [], categories: [], statuses: [] };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Complaint Intelligence"
        subtitle="Search, filter, register live municipal grievances, and inspect AI cluster assignments."
        actions={
          <button
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white"
          >
            <FilePlus2 className="w-4 h-4" />
            Add New Complaint
          </button>
        }
      />

      {/* Filter Bar */}
      <Card>
        <form onSubmit={handleSearchSubmit} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative sm:col-span-2">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
              placeholder="Search by Complaint ID, description, or locality..."
              className="w-full pl-9 pr-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-xs text-white focus:outline-none focus:border-cyan-500"
            />
          </div>
          <select
            value={filters.department}
            onChange={(e) => setFilters({ ...filters, department: e.target.value, page: 1 })}
            className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-xs text-slate-200"
          >
            <option value="">All Departments</option>
            {facets.departments.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
          <select
            value={filters.ward}
            onChange={(e) => setFilters({ ...filters, ward: e.target.value, page: 1 })}
            className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-xs text-slate-200"
          >
            <option value="">All Wards</option>
            {facets.wards.map((w) => <option key={w} value={w}>{w}</option>)}
          </select>
          <select
            value={filters.category}
            onChange={(e) => setFilters({ ...filters, category: e.target.value, page: 1 })}
            className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-xs text-slate-200"
          >
            <option value="">All Categories</option>
            {facets.categories.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select
            value={filters.status}
            onChange={(e) => setFilters({ ...filters, status: e.target.value, page: 1 })}
            className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-xs text-slate-200"
          >
            <option value="">All Statuses</option>
            {facets.statuses.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <input
            type="date"
            value={filters.date_from}
            onChange={(e) => setFilters({ ...filters, date_from: e.target.value, page: 1 })}
            className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-xs text-slate-200"
          />
          <div className="flex gap-2">
            <button type="submit" className="flex-1 px-3 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white">
              Search
            </button>
            <button
              type="button"
              onClick={() => {
                const reset = { search: '', department: '', ward: '', category: '', status: '', date_from: '', date_to: '', page: 1, page_size: 20 };
                setFilters(reset);
                loadComplaints(reset);
              }}
              className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-300"
            >
              Reset
            </button>
          </div>
        </form>
      </Card>

      {error && <ErrorBanner message={error} onRetry={() => loadComplaints(filters)} />}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card title={`Grievance Registry (${data?.total ?? 0})`} className={selectedDetail ? 'xl:col-span-2' : 'xl:col-span-3'}>
          {loading ? (
            <LoadingSkeleton rows={6} />
          ) : data?.items?.length ? (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="pb-3 pr-3 font-medium">ID / Source</th>
                      <th className="pb-3 pr-3 font-medium">Department &amp; Category</th>
                      <th className="pb-3 pr-3 font-medium">Ward</th>
                      <th className="pb-3 pr-3 font-medium">Description</th>
                      <th className="pb-3 pr-3 font-medium">Cluster</th>
                      <th className="pb-3 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {data.items.map((c) => (
                      <tr
                        key={c.complaint_id}
                        onClick={() => openDetail(c.complaint_id)}
                        className="hover:bg-slate-800/40 cursor-pointer transition-colors"
                      >
                        <td className="py-3 pr-3 align-top">
                          <div className="font-mono text-cyan-300 font-medium">{c.complaint_id}</div>
                          <span className={`inline-block mt-1 px-1.5 py-0.5 rounded text-[10px] ${c.is_synthetic ? 'bg-amber-500/15 text-amber-300' : 'bg-emerald-500/15 text-emerald-300'}`}>
                            {c.is_synthetic ? 'Synthetic' : 'Live'}
                          </span>
                        </td>
                        <td className="py-3 pr-3 align-top">
                          <div className="text-slate-100 font-medium">{c.department}</div>
                          <div className="text-slate-400">{c.category}</div>
                        </td>
                        <td className="py-3 pr-3 align-top text-slate-300">
                          <div>{c.ward}</div>
                          {c.coords_missing && <span className="text-[10px] text-amber-400">GPS missing</span>}
                        </td>
                        <td className="py-3 pr-3 align-top text-slate-300 max-w-xs">
                          <p className="line-clamp-2">{c.description}</p>
                        </td>
                        <td className="py-3 pr-3 align-top font-mono">
                          {c.cluster_code ? (
                            <span className={c.is_noise ? 'text-slate-500' : 'text-cyan-400'}>
                              {c.cluster_code}
                            </span>
                          ) : (
                            <span className="text-slate-500">Pending AI</span>
                          )}
                        </td>
                        <td className="py-3 align-top space-y-1">
                          <StatusBadge value={c.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex items-center justify-between pt-4 mt-4 border-t border-slate-800 text-xs text-slate-400">
                <span>
                  Page {data.page} of {data.total_pages} ({data.total} total)
                </span>
                <div className="flex gap-2">
                  <button
                    disabled={data.page <= 1}
                    onClick={() => setFilters({ ...filters, page: filters.page - 1 })}
                    className="px-3 py-1.5 rounded-lg bg-slate-800 disabled:opacity-40 hover:bg-slate-700 text-slate-200"
                  >
                    Previous
                  </button>
                  <button
                    disabled={data.page >= data.total_pages}
                    onClick={() => setFilters({ ...filters, page: filters.page + 1 })}
                    className="px-3 py-1.5 rounded-lg bg-slate-800 disabled:opacity-40 hover:bg-slate-700 text-slate-200"
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          ) : (
            <EmptyState title="No complaints match current filters" description="Try clearing filters or submit a new complaint." />
          )}
        </Card>

        {selectedDetail && (
          <Card
            title={`Complaint ${selectedDetail.complaint.complaint_id}`}
            subtitle={`${selectedDetail.complaint.department} · ${selectedDetail.complaint.ward}`}
            action={
              <button onClick={() => setSelectedDetail(null)} className="text-slate-400 hover:text-white">
                <X className="w-4 h-4" />
              </button>
            }
          >
            {detailLoading ? (
              <LoadingSkeleton rows={4} />
            ) : (
              <div className="space-y-4 text-xs">
                <div className="flex flex-wrap gap-2">
                  <StatusBadge value={selectedDetail.complaint.status} />
                  <StatusBadge value={selectedDetail.complaint.priority} />
                  <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                    {selectedDetail.complaint.is_synthetic ? 'Synthetic Demo Record' : 'Live Submission'}
                  </span>
                </div>
                <p className="text-sm text-slate-200 leading-relaxed">{selectedDetail.complaint.description}</p>

                <div className="p-3 rounded-lg bg-[#090e1a] border border-slate-800 space-y-1.5">
                  <div className="font-semibold text-slate-200">AI Cluster &amp; Recurrence Context</div>
                  {selectedDetail.cluster_assignment ? (
                    <>
                      <div className="text-cyan-300 font-mono">
                        {selectedDetail.cluster_assignment.cluster_code} — {selectedDetail.cluster_assignment.title}
                      </div>
                      <div className="text-slate-400">
                        Membership score: {selectedDetail.cluster_assignment.membership_score} · Cross-dept:{' '}
                        {(selectedDetail.cluster_assignment.departments_involved || []).join(', ')}
                      </div>
                    </>
                  ) : (
                    <div className="text-slate-400">Not clustered yet. Run AI Clustering Lab to assign.</div>
                  )}
                  <div className="text-slate-400 pt-1">
                    Ward recurrence context: {selectedDetail.recurrence_context.ward_reopened_or_escalated} reopened/escalated out of{' '}
                    {selectedDetail.recurrence_context.ward_total_complaints} complaints in this ward.
                  </div>
                </div>

                <div>
                  <div className="font-semibold text-slate-200 mb-2">
                    Related Complaints ({selectedDetail.related_complaints.length})
                  </div>
                  <div className="space-y-2 max-h-64 overflow-y-auto">
                    {selectedDetail.related_complaints.map((rel) => (
                      <div
                        key={rel.complaint_id}
                        onClick={() => openDetail(rel.complaint_id)}
                        className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800 hover:border-cyan-500/30 cursor-pointer"
                      >
                        <div className="flex justify-between">
                          <span className="font-mono text-cyan-400">{rel.complaint_id}</span>
                          <span className="text-slate-400">{rel.department}</span>
                        </div>
                        <p className="text-slate-300 mt-1 line-clamp-2">{rel.description}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </Card>
        )}
      </div>

      {/* Add Complaint Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-[#0e1525] border border-slate-700 rounded-xl w-full max-w-lg p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-semibold text-white">Register New Municipal Grievance</h3>
              <button onClick={() => setCreateOpen(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleCreateSubmit} className="space-y-3 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 mb-1">Department</label>
                  <select
                    value={form.department_name}
                    onChange={(e) => setForm({ ...form, department_name: e.target.value })}
                    className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
                  >
                    {(facets.departments.length ? facets.departments : ['Roads & Highways', 'Water Supply', 'Stormwater & Drainage', 'Street Lighting & Power', 'Solid Waste & Sanitation', 'Traffic & Signals']).map((d) => (
                      <option key={d} value={d}>{d}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Category</label>
                  <input
                    required
                    value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value })}
                    className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Ward</label>
                  <input
                    required
                    value={form.ward}
                    onChange={(e) => setForm({ ...form, ward: e.target.value })}
                    className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Locality</label>
                  <input
                    value={form.locality}
                    onChange={(e) => setForm({ ...form, locality: e.target.value })}
                    className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Latitude (optional)</label>
                  <input
                    type="number"
                    step="any"
                    value={form.latitude}
                    onChange={(e) => setForm({ ...form, latitude: e.target.value })}
                    placeholder="e.g. 18.5308"
                    className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Longitude (optional)</label>
                  <input
                    type="number"
                    step="any"
                    value={form.longitude}
                    onChange={(e) => setForm({ ...form, longitude: e.target.value })}
                    placeholder="e.g. 73.8475"
                    className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
                  />
                </div>
              </div>
              <div>
                <label className="block text-slate-300 mb-1">Description</label>
                <textarea
                  required
                  minLength={8}
                  rows={3}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  placeholder="Describe the observed infrastructure issue, location cues, and recurrence..."
                  className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-white"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 rounded-lg bg-slate-800 text-slate-200">
                  Cancel
                </button>
                <button type="submit" disabled={submitting} className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold">
                  {submitting ? 'Saving...' : 'Submit Complaint'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
