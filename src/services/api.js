const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

const TOKEN_STORAGE_KEY = 'civicpulse_auth_token';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      message = err.detail || err.message || message;
    } catch {
      // Ignore JSON parse failures on non-JSON responses
    }
    const error = new Error(message);
    error.status = res.status;
    throw error;
  }

  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return res.json();
  }
  return res.text();
}

export const api = {
  getHealth: () => request('/health'),
  login: (username, password) =>
    request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  getMe: () => request('/auth/me'),
  getDashboardSummary: () => request('/dashboard/summary'),
  getComplaints: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.append(k, String(v));
    });
    return request(`/complaints?${qs.toString()}`);
  },
  getComplaintDetail: (id) => request(`/complaints/${encodeURIComponent(id)}`),
  createComplaint: (payload) =>
    request('/complaints', { method: 'POST', body: JSON.stringify(payload) }),
  updateComplaint: (id, payload) =>
    request(`/complaints/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  getClusters: () => request('/clusters'),
  runAnalysis: (payload = {}) =>
    request('/analysis/run', { method: 'POST', body: JSON.stringify(payload) }),
  getRootCauses: () => request('/root-causes'),
  getRootCauseDetail: (id) => request(`/root-causes/${encodeURIComponent(id)}`),
  verifyRootCause: (id, statusValue = 'Verified for Action') =>
    request(`/root-causes/${encodeURIComponent(id)}/verify?status_value=${encodeURIComponent(statusValue)}`, {
      method: 'POST',
    }),
  getCrossDeptPatterns: () => request('/cross-department-patterns'),
  getHotspots: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.append(k, String(v));
    });
    return request(`/hotspots?${qs.toString()}`);
  },
  getRisks: (riskLevel = '') => request(`/risks${riskLevel ? `?risk_level=${encodeURIComponent(riskLevel)}` : ''}`),
  getRecommendations: (status = '') => request(`/recommendations${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  approveRecommendation: (id, payload) =>
    request(`/recommendations/${id}/approve`, { method: 'POST', body: JSON.stringify(payload || {}) }),
  rejectRecommendation: (id, payload) =>
    request(`/recommendations/${id}/reject`, { method: 'POST', body: JSON.stringify(payload || {}) }),
  getWorkOrders: () => request('/work-orders'),
  createWorkOrder: (payload) =>
    request('/work-orders', { method: 'POST', body: JSON.stringify(payload) }),
  patchWorkOrder: (id, payload) =>
    request(`/work-orders/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  getInterventions: () => request('/interventions'),
  verifyIntervention: (id, payload) =>
    request(`/interventions/${id}/verify`, { method: 'POST', body: JSON.stringify(payload) }),
  submitFeedback: (payload) =>
    request('/feedback', { method: 'POST', body: JSON.stringify(payload) }),
  getEvaluation: () => request('/evaluation'),
  getReportAnalytics: () => request('/reports/analytics'),
  getExportCsvUrl: () => `${API_BASE}/reports/export`,
  getAdminStatus: () => request('/admin/status'),
  getDepartments: () => request('/admin/departments'),
  createDepartment: (payload) =>
    request('/admin/departments', { method: 'POST', body: JSON.stringify(payload) }),
  getUsers: () => request('/admin/users'),
  getAuditLogs: (limit = 40) => request(`/admin/audit-logs?limit=${limit}`),
  importCsv: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/admin/import-csv', { method: 'POST', body: fd });
  },
};
