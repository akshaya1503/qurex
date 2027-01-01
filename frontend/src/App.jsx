import { Navigate, Route, Routes } from 'react-router-dom'
import ProtectedRoute from './components/ProtectedRoute'
import AppLayout from './layouts/AppLayout'
import { AuthPage, LandingPage } from './pages/PublicPages'
import { CentersPage, CustomerDashboard, HistoryPage } from './pages/CustomerPages'
import { AdminDashboard, AnalyticsPage, ManagementPage, ProfilePage, StaffDashboard } from './pages/OperationsPages'

export default function App() {
  return <Routes>
    <Route path="/" element={<LandingPage />} />
    <Route path="/login" element={<AuthPage mode="login" />} />
    <Route path="/register" element={<AuthPage mode="register" />} />
    <Route element={<ProtectedRoute />}>
      <Route path="/app" element={<AppLayout />}>
        <Route index element={<RoleDashboard />} />
        <Route path="centers" element={<RoleCenters />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="team" element={<ManagementPage />} />
        <Route path="queue" element={<StaffDashboard />} />
        <Route path="profile" element={<ProfilePage />} />
      </Route>
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
}

import { useAuth } from './context/AuthContext'

function RoleDashboard() {
  const { user } = useAuth()
  if (user?.role === 'admin') return <AdminDashboard />
  if (user?.role === 'staff') return <StaffDashboard />
  return <CustomerDashboard />
}

function RoleCenters() {
  const { user } = useAuth()
  return user?.role === 'admin' ? <ManagementPage /> : <CentersPage />
}
