import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './hooks/useAuth';
import { ToastProvider } from './components/UIPrimitives';
import MainLayout from './layouts/MainLayout';
import DashboardPage from './pages/DashboardPage';
import ComplaintsPage from './pages/ComplaintsPage';
import ClusteringLabPage from './pages/ClusteringLabPage';
import RootCauseExplorerPage from './pages/RootCauseExplorerPage';
import GeoIntelligencePage from './pages/GeoIntelligencePage';
import RiskPredictorPage from './pages/RiskPredictorPage';
import PreventiveActionPage from './pages/PreventiveActionPage';
import ResolutionVerificationPage from './pages/ResolutionVerificationPage';
import ReportsEvaluationPage from './pages/ReportsEvaluationPage';
import SettingsAdminPage from './pages/SettingsAdminPage';

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<MainLayout />}>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/complaints" element={<ComplaintsPage />} />
              <Route path="/clustering" element={<ClusteringLabPage />} />
              <Route path="/root-causes" element={<RootCauseExplorerPage />} />
              <Route path="/geo" element={<GeoIntelligencePage />} />
              <Route path="/risk-predictor" element={<RiskPredictorPage />} />
              <Route path="/preventive-actions" element={<PreventiveActionPage />} />
              <Route path="/verification" element={<ResolutionVerificationPage />} />
              <Route path="/reports" element={<ReportsEvaluationPage />} />
              <Route path="/settings" element={<SettingsAdminPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}
