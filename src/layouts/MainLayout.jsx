import React, { useEffect, useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  BarChart3,
  CheckCircle2,
  Cpu,
  Database,
  FileText,
  GitBranch,
  LayoutDashboard,
  Lock,
  LogOut,
  MapPin,
  Menu,
  ShieldAlert,
  Settings,
  Wrench,
  X,
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../components/UIPrimitives';

const NAV_ITEMS = [
  { to: '/', label: 'Executive Dashboard', icon: LayoutDashboard, end: true },
  { to: '/complaints', label: 'Complaint Intelligence', icon: FileText },
  { to: '/clustering', label: 'AI Clustering Lab', icon: Cpu },
  { to: '/root-causes', label: 'Root Cause Explorer', icon: GitBranch },
  { to: '/geo', label: 'Geographic Intelligence', icon: MapPin },
  { to: '/risk-predictor', label: 'Repeat Risk Predictor', icon: ShieldAlert },
  { to: '/preventive-actions', label: 'Preventive Action Center', icon: Wrench },
  { to: '/verification', label: 'Resolution Verification', icon: CheckCircle2 },
  { to: '/reports', label: 'Reports & Evaluation', icon: BarChart3 },
  { to: '/settings', label: 'Settings & Admin', icon: Settings },
];

export default function MainLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const { user, signIn, signOut, loginModalOpen, setLoginModalOpen } = useAuth();
  const { addToast } = useToast();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [authSubmitting, setAuthSubmitting] = useState(false);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => setHealth(null));
  }, []);

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setAuthSubmitting(true);
    try {
      const signed = await signIn(username, password);
      addToast(`Signed in as ${signed.full_name} (${signed.role})`, 'success');
      setPassword('');
    } catch (err) {
      addToast(err.message || 'Authentication failed', 'error');
    } finally {
      setAuthSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-[#070b14] text-slate-100">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Persistent Left Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-[#0b1120] border-r border-slate-800/80 flex flex-col transition-transform duration-200 no-print ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-800/80">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-cyan-500/15 border border-cyan-400/40 flex items-center justify-center">
              <Activity className="w-4 h-4 text-cyan-400" />
            </div>
            <div>
              <div className="text-sm font-semibold text-white tracking-tight">CivicPulse AI</div>
              <div className="text-[11px] text-cyan-400/90 font-medium tracking-wider uppercase">
                Nivaran Intelligence
              </div>
            </div>
          </div>
          <button
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden text-slate-400 hover:text-white"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/50 border border-transparent'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800/80 text-xs space-y-2">
          <div className="flex items-center justify-between text-slate-400">
            <span className="flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5 text-cyan-400" />
              Database
            </span>
            <span className="text-slate-200 font-mono uppercase">
              {health?.database?.backend || 'connecting'}
            </span>
          </div>
          <div className="flex items-center justify-between text-slate-400">
            <span>AI Embedding</span>
            <span className="text-slate-200 font-mono text-[11px]">
              {health?.ai_engine?.fallback_active ? 'TF-IDF Fallback' : 'Transformer'}
            </span>
          </div>
          <div className="pt-1 text-[11px] text-amber-300/90 bg-amber-500/10 border border-amber-500/20 rounded-md px-2.5 py-1.5">
            Synthetic demo records are explicitly tagged &amp; separated from live entries.
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-[#0b1120]/80 backdrop-blur border-b border-slate-800/80 px-4 sm:px-6 flex items-center justify-between gap-4 sticky top-0 z-20 no-print">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-300 hover:bg-slate-800"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-400">
              <span className="w-2 h-2 rounded-full bg-emerald-400" />
              <span>Decision-Support Command Center</span>
              <span className="text-slate-600">|</span>
              <span className="text-slate-300 tabular-nums">
                {health?.complaints_count ?? '—'} records indexed
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs bg-amber-500/10 text-amber-300 border border-amber-500/25">
              <AlertOctagon className="w-3.5 h-3.5" />
              Hypotheses Require Human Verification
            </span>

            {user ? (
              <div className="flex items-center gap-2.5">
                <div className="text-right hidden sm:block">
                  <div className="text-xs font-medium text-white">{user.full_name}</div>
                  <div className="text-[11px] text-cyan-400 uppercase">{user.role}</div>
                </div>
                <button
                  onClick={() => {
                    signOut();
                    addToast('Signed out of officer session.', 'info');
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-200"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Sign Out
                </button>
              </div>
            ) : (
              <button
                onClick={() => setLoginModalOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/40 text-xs font-medium text-cyan-200"
              >
                <Lock className="w-3.5 h-3.5" />
                Officer Sign In
              </button>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {/* Sign In Modal */}
      {loginModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 no-print">
          <div className="bg-[#0e1525] border border-slate-700 rounded-xl w-full max-w-md p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-semibold text-white">Municipal Authority Sign In</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Required for approving preventive actions, work orders, and admin changes.
                </p>
              </div>
              <button
                onClick={() => setLoginModalOpen(false)}
                className="text-slate-400 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleLoginSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Username / Email</label>
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="admin@civicpulse.local"
                  className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-sm text-white focus:outline-none focus:border-cyan-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password from .env / README.md"
                  className="w-full px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-sm text-white focus:outline-none focus:border-cyan-500"
                />
              </div>
              <p className="text-[11px] text-slate-400 bg-slate-900/80 border border-slate-800 rounded-lg p-2.5">
                Demo account credentials are documented in <code className="text-cyan-300">README.md</code> and{' '}
                <code className="text-cyan-300">.env.example</code>. Passwords are verified via PBKDF2-HMAC-SHA256.
              </p>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setLoginModalOpen(false)}
                  className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={authSubmitting}
                  className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-xs font-semibold text-white"
                >
                  {authSubmitting ? 'Signing In...' : 'Sign In'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
