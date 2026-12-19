import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, KeyRound, Mail } from 'lucide-react'
import AuthLayout from '@/components/auth/AuthLayout'
import { setAuthenticated, setCurrentUser } from '@/services/auth'
import { loginUser } from '@/services/api'

export default function LoginPage() {
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError('')
    setSubmitting(true)
    try {
      const user = await loginUser({ email: form.get('email'), operator_key: form.get('operator_key') })
      const remember = form.get('remember') === 'on'
      setCurrentUser(user, remember)
      setAuthenticated(remember)
      navigate('/', { replace: true })
    } catch (loginError) {
      setError(loginError.message || 'Failed to authenticate operator.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      eyebrow="Operator authentication"
      title="Welcome back, operator."
      description="Sign in to access live telemetry, incidents, and autonomous healing controls."
      footer={<>Need an operator account? <Link to="/register" className="text-primary transition-colors hover:text-accent">Request access</Link></>}
    >
      <form className="space-y-5" onSubmit={handleSubmit}>
        <label className="block">
          <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Operator email</span>
          <span className="relative block">
            <Mail className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <input name="email" type="email" autoComplete="email" placeholder="operator@company.com" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required />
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

        {error && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive">{error}</p>}

        <button type="submit" disabled={submitting} className="flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground transition-all hover:bg-primary/90 hover:shadow-glow-primary disabled:cursor-not-allowed disabled:opacity-60">
          {submitting ? 'Authenticating...' : 'Authenticate'} <ArrowRight className="size-4" />
        </button>
      </form>
    </AuthLayout>
  )
}
