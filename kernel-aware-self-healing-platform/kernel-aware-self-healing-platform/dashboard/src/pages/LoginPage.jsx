import React, { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, CheckCircle2, KeyRound, Mail, Plus, Server } from 'lucide-react'
import AuthLayout from '@/components/auth/AuthLayout'
import { setAuthenticated, setCurrentUser } from '@/services/auth'
import { getUserSystems, loginUser } from '@/services/api'
import { setConfiguredSystemId } from '@/services/system'

export default function LoginPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const [step, setStep] = useState('credentials')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [pendingUser, setPendingUser] = useState(null)
  const [systems, setSystems] = useState([])
  const [rememberSession, setRememberSession] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError('')
    setSubmitting(true)
    try {
      const user = await loginUser({ email: form.get('email'), operator_key: form.get('operator_key') })
      const assignedSystems = await getUserSystems(user.user_id)
      setPendingUser(user)
      setSystems(assignedSystems)
      setRememberSession(form.get('remember') === 'on')
      setStep('systems')
    } catch (loginError) {
      setError(loginError.message || 'Failed to authenticate or load assigned systems.')
    } finally {
      setSubmitting(false)
    }
  }

  function handleSystemSelect(system) {
    try {
      setCurrentUser(pendingUser, rememberSession)
      setConfiguredSystemId(system.id, rememberSession)
      setAuthenticated(rememberSession)
      navigate('/', { replace: true })
    } catch (selectionError) {
      setError(selectionError.message || 'Could not select this system.')
    }
  }

  function handleAddSystem() {
    try {
      setCurrentUser(pendingUser, rememberSession)
      setAuthenticated(rememberSession)
      navigate('/profile', {
        replace: true,
        state: { addInitialSystem: true, rememberSession },
      })
    } catch (selectionError) {
      setError(selectionError.message || 'Could not open system setup.')
    }
  }

  const title = step === 'credentials' ? 'Welcome back, operator.' : 'Select a system.'
  const description = step === 'credentials'
    ? 'Sign in to access live telemetry, incidents, and autonomous healing controls.'
    : `Choose a system to open as ${pendingUser?.operator_name || 'your operator account'}.`

  return (
    <AuthLayout
      eyebrow="Operator authentication"
      title={title}
      description={description}
      footer={step === 'credentials'
        ? <>Need an operator account? <Link to="/register" className="text-primary transition-colors hover:text-accent">Request access</Link></>
        : <>Signed in as {pendingUser?.email}</>}
    >
      {step === 'credentials' ? <form className="space-y-5" onSubmit={handleSubmit}>
        <label className="block">
          <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Operator email</span>
          <span className="relative block">
            <Mail className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <input name="email" type="email" autoComplete="email" defaultValue={location.state?.accountCreated ? location.state.email : ''} placeholder="operator@company.com" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required />
          </span>
        </label>

        <label className="block">
          <span className="mb-2 flex items-center justify-between font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
            <span>Password</span>
            <Link to="/forgot-key" className="normal-case tracking-normal text-primary hover:text-accent">Forgot password?</Link>
          </span>
          <span className="relative block">
            <KeyRound className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <input name="operator_key" type="password" autoComplete="current-password" placeholder="••••••••••••" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required />
          </span>
        </label>

        <label className="flex items-center gap-2 text-xs text-muted-foreground">
          <input name="remember" type="checkbox" className="size-3.5 accent-primary" />
          Keep this operator session active
        </label>

        {location.state?.accountCreated && <p role="status" className="rounded-md border border-primary/20 bg-primary/5 px-3 py-2 font-mono text-xs text-primary">Account created successfully. Sign in with your email and password.</p>}
        {error && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive">{error}</p>}

        <button type="submit" disabled={submitting} className="flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground transition-all hover:bg-primary/90 hover:shadow-glow-primary disabled:cursor-not-allowed disabled:opacity-60">
          {submitting ? 'Authenticating...' : 'Authenticate'} <ArrowRight className="size-4" />
        </button>
      </form> : (
        <div className="space-y-4">
          {error && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive">{error}</p>}
          {systems.length === 0 ? (
            <div className="space-y-4">
              <p role="status" className="rounded-md border border-border bg-background/60 px-4 py-4 text-sm leading-6 text-muted-foreground">
                No systems are assigned to this account yet. Add a system to finish setting up your workspace.
              </p>
              <button
                type="button"
                onClick={handleAddSystem}
                className="flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground transition-all hover:bg-primary/90 hover:shadow-glow-primary"
              >
                <Plus className="size-4" /> Add new system
              </button>
            </div>
          ) : (
            <div className="max-h-[55vh] space-y-3 overflow-y-auto pr-1">
              {systems.map((system) => (
                <button
                  type="button"
                  key={system.id}
                  onClick={() => handleSystemSelect(system)}
                  className="w-full rounded-md border border-border bg-background/60 p-4 text-left transition-colors hover:border-primary/50 hover:bg-primary/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <div className="flex items-start gap-3">
                    <span className="flex size-9 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
                      <Server className="size-4" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center justify-between gap-3">
                        <span className="truncate font-medium text-foreground">{system.hostname}</span>
                        <span className="inline-flex shrink-0 items-center gap-1 font-mono text-[9px] uppercase tracking-wider text-primary">
                          <CheckCircle2 className="size-3" /> Select
                        </span>
                      </span>
                      <span className="mt-1 block font-mono text-[10px] text-muted-foreground">
                        {system.ip_address || 'IP not set'} · {system.environment || 'Environment not set'}
                      </span>
                    </span>
                  </div>
                  <span className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 border-t border-border pt-3 text-xs">
                    <span className="text-muted-foreground">Operating system</span>
                    <span className="truncate text-right text-foreground">{[system.os_name, system.os_version].filter(Boolean).join(' ') || 'Not specified'}</span>
                    <span className="text-muted-foreground">Architecture</span>
                    <span className="truncate text-right text-foreground">{system.architecture || 'Not specified'}</span>
                    <span className="text-muted-foreground">Status</span>
                    <span className="text-right capitalize text-foreground">{system.status || 'Unknown'}</span>
                  </span>
                </button>
              ))}
            </div>
          )}
          <button
            type="button"
            onClick={() => {
              setStep('credentials')
              setPendingUser(null)
              setSystems([])
              setError('')
            }}
            className="flex items-center gap-2 font-mono text-xs text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="size-3.5" /> Back to sign in
          </button>
        </div>
      )}
    </AuthLayout>
  )
}
