import React, { createContext, useContext, useState } from 'react';
import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const addToast = (message, type = 'info') => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  };

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-md no-print">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`flex items-start gap-2.5 px-4 py-3 rounded-lg border shadow-xl text-sm backdrop-blur ${
              t.type === 'success'
                ? 'bg-emerald-950/90 border-emerald-500/40 text-emerald-100'
                : t.type === 'error'
                ? 'bg-rose-950/90 border-rose-500/40 text-rose-100'
                : 'bg-slate-900/95 border-cyan-500/40 text-slate-100'
            }`}
          >
            {t.type === 'success' && <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />}
            {t.type === 'error' && <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />}
            {t.type === 'info' && <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />}
            <span className="flex-1">{t.message}</span>
            <button
              onClick={() => setToasts((prev) => prev.filter((x) => x.id !== t.id))}
              className="text-slate-400 hover:text-white"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
      <div>
        <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-white">{title}</h1>
        {subtitle && <p className="text-sm text-slate-400 mt-1">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function Card({ title, subtitle, action, children, className = '' }) {
  return (
    <div className={`bg-[#0e1525] border border-slate-800/80 rounded-xl p-5 shadow-sm print-card ${className}`}>
      {(title || action) && (
        <div className="flex items-start justify-between gap-3 mb-4">
          <div>
            {title && <h2 className="text-sm font-semibold text-slate-100 tracking-wide">{title}</h2>}
            {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </div>
  );
}

export function StatusBadge({ value }) {
  const v = String(value || 'Unknown');
  const map = {
    Resolved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    'Verified Effective': 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    'Verified for Action': 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    Completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    Approved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    Low: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    'In Progress': 'bg-blue-500/15 text-blue-300 border-blue-500/30',
    Monitoring: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
    'Work Order Created': 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
    Created: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
    Dispatched: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
    Medium: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    Open: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    'Pending Review': 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    'Hypothesis - Requires Verification': 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    High: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    Critical: 'bg-rose-500/20 text-rose-200 border-rose-500/40',
    Reopened: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    Escalated: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    'Recurrence Detected': 'bg-rose-500/20 text-rose-200 border-rose-500/40',
    'Unresolved Root Cause': 'bg-rose-500/20 text-rose-200 border-rose-500/40',
    Rejected: 'bg-slate-700/40 text-slate-300 border-slate-600/40',
    'Insufficient Evidence': 'bg-slate-700/40 text-slate-300 border-slate-600/40',
  };
  const cls = map[v] || 'bg-slate-800 text-slate-300 border-slate-700';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${cls}`}>
      {v}
    </span>
  );
}

export function LoadingSkeleton({ rows = 4 }) {
  return (
    <div className="space-y-3 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-14 bg-slate-800/60 rounded-xl border border-slate-800" />
      ))}
    </div>
  );
}

export function ErrorBanner({ message, onRetry }) {
  return (
    <div className="bg-rose-950/40 border border-rose-500/30 rounded-xl p-4 flex items-center justify-between gap-4 text-sm text-rose-200">
      <div className="flex items-center gap-2.5">
        <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0" />
        <span>{message || 'Failed to load data from backend API.'}</span>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 text-xs font-medium"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="border border-dashed border-slate-800 rounded-xl p-8 text-center">
      {Icon && <Icon className="w-8 h-8 text-slate-500 mx-auto mb-3" />}
      <h3 className="text-sm font-medium text-slate-200">{title}</h3>
      {description && <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
