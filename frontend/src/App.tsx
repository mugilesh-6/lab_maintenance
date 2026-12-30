import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/AppShell';
import { LoadingSkeleton } from '@/components/ui';
import { AuthProvider, getDashboardPathForRole, useAuth } from '@/hooks/useAuth';
import { ThemeProvider } from '@/hooks/useTheme';
import { ToastProvider } from '@/hooks/useToast';
import type { UserRole } from '@/types';

import { LandingPage } from '@/pages/LandingPage';
import { ForgotPasswordPage, LoginPage, RegisterPage } from '@/pages/auth/AuthPages';
import { QrScanPage } from '@/pages/QrScanPage';

import { LiveDashboardPage } from '@/features/dashboard/LiveDashboardPage';
import { LaboratoriesPage } from '@/features/laboratories/LaboratoriesPage';
import { ComputersPage } from '@/features/computers/ComputersPage';
import { QrManagementPage } from '@/features/computers/QrManagementPage';
import { ReportFaultPage } from '@/features/complaints/ReportFaultPage';
import { ComplaintsPage } from '@/features/complaints/ComplaintsPage';
import { MaintenancePage } from '@/features/maintenance/MaintenancePage';
import { SparePartsPage } from '@/features/maintenance/SparePartsPage';
import { ReservationsPage } from '@/features/reservations/ReservationsPage';
import { AnalyticsPage } from '@/features/analytics/AnalyticsPage';
import { ReportsPage } from '@/features/analytics/ReportsPage';
import { UsersPage } from '@/features/admin/UsersPage';
import { AuditLogsPage } from '@/features/admin/AuditLogsPage';
import { AnnouncementsPage } from '@/features/shared/AnnouncementsPage';
import { FeedbackPage } from '@/features/shared/FeedbackPage';
import { ProfilePage } from '@/features/shared/ProfilePage';

const ProtectedRoute: React.FC<{
  allowedRoles: UserRole[];
  children: React.ReactNode;
}> = ({ allowedRoles, children }) => {
  const { user, loading, isAuthenticated } = useAuth();

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl p-10">
        <LoadingSkeleton rows={6} />
      </div>
    );
  }
  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace />;
  }
  if (!allowedRoles.includes(user.role)) {
    return <Navigate to={getDashboardPathForRole(user.role)} replace />;
  }
  return <AppShell>{children}</AppShell>;
};

export const App: React.FC = () => (
  <ThemeProvider>
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Public */}
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/qr/:token" element={<QrScanPage />} />

            {/* Student Portal */}
            <Route path="/student" element={<ProtectedRoute allowedRoles={['STUDENT']}><LiveDashboardPage /></ProtectedRoute>} />
            <Route path="/student/labs" element={<ProtectedRoute allowedRoles={['STUDENT']}><ComputersPage /></ProtectedRoute>} />
            <Route path="/student/report" element={<ProtectedRoute allowedRoles={['STUDENT']}><ReportFaultPage /></ProtectedRoute>} />
            <Route path="/student/complaints" element={<ProtectedRoute allowedRoles={['STUDENT']}><ComplaintsPage /></ProtectedRoute>} />
            <Route path="/student/reservations" element={<ProtectedRoute allowedRoles={['STUDENT']}><ReservationsPage /></ProtectedRoute>} />
            <Route path="/student/announcements" element={<ProtectedRoute allowedRoles={['STUDENT']}><AnnouncementsPage /></ProtectedRoute>} />
            <Route path="/student/feedback" element={<ProtectedRoute allowedRoles={['STUDENT']}><FeedbackPage /></ProtectedRoute>} />
            <Route path="/student/profile" element={<ProtectedRoute allowedRoles={['STUDENT']}><ProfilePage /></ProtectedRoute>} />

            {/* Lab Assistant Portal */}
            <Route path="/assistant" element={<ProtectedRoute allowedRoles={['LAB_ASSISTANT']}><LiveDashboardPage /></ProtectedRoute>} />
            <Route path="/assistant/computers" element={<ProtectedRoute allowedRoles={['LAB_ASSISTANT']}><ComputersPage /></ProtectedRoute>} />
            <Route path="/assistant/complaints" element={<ProtectedRoute allowedRoles={['LAB_ASSISTANT']}><ComplaintsPage /></ProtectedRoute>} />
            <Route path="/assistant/maintenance" element={<ProtectedRoute allowedRoles={['LAB_ASSISTANT']}><MaintenancePage /></ProtectedRoute>} />
            <Route path="/assistant/qr" element={<ProtectedRoute allowedRoles={['LAB_ASSISTANT']}><QrManagementPage /></ProtectedRoute>} />
            <Route path="/assistant/announcements" element={<ProtectedRoute allowedRoles={['LAB_ASSISTANT']}><AnnouncementsPage /></ProtectedRoute>} />
            <Route path="/assistant/reports" element={<ProtectedRoute allowedRoles={['LAB_ASSISTANT']}><ReportsPage /></ProtectedRoute>} />
            <Route path="/assistant/profile" element={<ProtectedRoute allowedRoles={['LAB_ASSISTANT']}><ProfilePage /></ProtectedRoute>} />

            {/* Technician Portal */}
            <Route path="/technician" element={<ProtectedRoute allowedRoles={['TECHNICIAN']}><LiveDashboardPage /></ProtectedRoute>} />
            <Route path="/technician/assignments" element={<ProtectedRoute allowedRoles={['TECHNICIAN']}><ComplaintsPage /></ProtectedRoute>} />
            <Route path="/technician/maintenance" element={<ProtectedRoute allowedRoles={['TECHNICIAN']}><MaintenancePage /></ProtectedRoute>} />
            <Route path="/technician/spare-parts" element={<ProtectedRoute allowedRoles={['TECHNICIAN']}><SparePartsPage /></ProtectedRoute>} />
            <Route path="/technician/analytics" element={<ProtectedRoute allowedRoles={['TECHNICIAN']}><AnalyticsPage /></ProtectedRoute>} />
            <Route path="/technician/profile" element={<ProtectedRoute allowedRoles={['TECHNICIAN']}><ProfilePage /></ProtectedRoute>} />

            {/* Administrator Portal */}
            <Route path="/admin" element={<ProtectedRoute allowedRoles={['ADMIN']}><LiveDashboardPage /></ProtectedRoute>} />
            <Route path="/admin/users" element={<ProtectedRoute allowedRoles={['ADMIN']}><UsersPage /></ProtectedRoute>} />
            <Route path="/admin/labs" element={<ProtectedRoute allowedRoles={['ADMIN']}><LaboratoriesPage /></ProtectedRoute>} />
            <Route path="/admin/computers" element={<ProtectedRoute allowedRoles={['ADMIN']}><ComputersPage /></ProtectedRoute>} />
            <Route path="/admin/qr" element={<ProtectedRoute allowedRoles={['ADMIN']}><QrManagementPage /></ProtectedRoute>} />
            <Route path="/admin/complaints" element={<ProtectedRoute allowedRoles={['ADMIN']}><ComplaintsPage /></ProtectedRoute>} />
            <Route path="/admin/maintenance" element={<ProtectedRoute allowedRoles={['ADMIN']}><MaintenancePage /></ProtectedRoute>} />
            <Route path="/admin/spare-parts" element={<ProtectedRoute allowedRoles={['ADMIN']}><SparePartsPage /></ProtectedRoute>} />
            <Route path="/admin/reservations" element={<ProtectedRoute allowedRoles={['ADMIN']}><ReservationsPage /></ProtectedRoute>} />
            <Route path="/admin/analytics" element={<ProtectedRoute allowedRoles={['ADMIN']}><AnalyticsPage /></ProtectedRoute>} />
            <Route path="/admin/reports" element={<ProtectedRoute allowedRoles={['ADMIN']}><ReportsPage /></ProtectedRoute>} />
            <Route path="/admin/announcements" element={<ProtectedRoute allowedRoles={['ADMIN']}><AnnouncementsPage /></ProtectedRoute>} />
            <Route path="/admin/audit-logs" element={<ProtectedRoute allowedRoles={['ADMIN']}><AuditLogsPage /></ProtectedRoute>} />
            <Route path="/admin/profile" element={<ProtectedRoute allowedRoles={['ADMIN']}><ProfilePage /></ProtectedRoute>} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  </ThemeProvider>
);

export default App;
