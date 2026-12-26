import React, { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Routes, Route, useLocation } from 'react-router-dom'
import Sidebar from '@/components/Sidebar'
import Navbar from '@/components/Navbar'
import StatusFooter from '@/components/StatusFooter'

// Import pages
import OverviewPage from '@/pages/OverviewPage'
import CpuPage from '@/pages/CpuPage'
import MemoryDiskPage from '@/pages/MemoryDiskPage'
import HardwarePage from '@/pages/HardwarePage'
import NetworkPage from '@/pages/NetworkPage'
import ProcessPage from '@/pages/ProcessPage'
import AlertsPage from '@/pages/AlertsPage'
import HealingPage from '@/pages/HealingPage'
import LogsPage from '@/pages/LogsPage'
import SettingsPage from '@/pages/SettingsPage'
import PolicyPage from '@/pages/PolicyPage'
import LoginPage from '@/pages/LoginPage'
import RegisterPage from '@/pages/RegisterPage'
import ForgotKeyPage from '@/pages/ForgotKeyPage'
import ProfilePage from '@/pages/ProfilePage'
import { canAccessPath, isAuthenticated } from '@/services/auth'
import { loadConfiguredSystemId } from '@/services/system'

function ProtectedDashboard() {
  const location = useLocation()
  const [ready, setReady] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!isAuthenticated()) return undefined

    let active = true
    loadConfiguredSystemId()
      .then(() => active && setReady(true))
      .catch((loadError) => active && setError(loadError))
    return () => { active = false }
  }, [])

  if (!isAuthenticated()) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  if (!canAccessPath(location.pathname)) {
    return <Navigate to="/" replace />
  }

  if (error) {
    return (
      <main role="alert" className="flex min-h-screen items-center justify-center bg-background p-6 text-center">
        <div>
          <p className="font-mono text-sm text-destructive">KAISP configuration could not be loaded.</p>
          <p className="mt-2 text-sm text-muted-foreground">Check that the Backend is reachable and KAISP_SYSTEM_ID is valid.</p>
        </div>
      </main>
    )
  }

  if (!ready) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-background">
        <div className="font-mono text-xs uppercase tracking-widest text-primary">Initializing secure dashboard...</div>
      </main>
    )
  }

  return (
    <DashboardLayout>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/cpu" element={<CpuPage />} />
        <Route path="/memory" element={<MemoryDiskPage />} />
        <Route path="/hardware" element={<HardwarePage />} />
        <Route path="/network" element={<NetworkPage />} />
        <Route path="/processes" element={<ProcessPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/healing-engine" element={<HealingPage />} />
        <Route path="/self-healing" element={<HealingPage />} />
        <Route path="/logs" element={<LogsPage />} />
        <Route path="/policy" element={<PolicyPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/profile" element={<ProfilePage />} />
      </Routes>
    </DashboardLayout>
  )
}

function DashboardLayout({ children }) {
  return (
    <div className="flex h-screen w-full overflow-hidden bg-background">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Navbar />
        <main className="flex-1 overflow-y-auto bg-canvas">
          <div className="mx-auto max-w-[1400px] px-6 py-7 lg:px-8">{children}</div>
        </main>
        <StatusFooter />
      </div>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-key" element={<ForgotKeyPage />} />
        <Route path="/*" element={<ProtectedDashboard />} />
      </Routes>
    </BrowserRouter>
  )
}
