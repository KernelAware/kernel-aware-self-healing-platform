import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, KeyRound, Mail, UserRound } from 'lucide-react'
import AuthLayout from '@/components/auth/AuthLayout'
import { registerUser } from '@/services/api'
import { setCurrentUser } from '@/services/auth'

export default function RegisterPage() {
  const [error, setError] = useState('')
  const [success, setSuccess] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSuccess(false)

    const formElement = event.currentTarget
    const form = new FormData(formElement)
    const operatorKey = form.get('operator_key')
    if (operatorKey !== form.get('confirm_key')) {
      setError('The operator keys do not match.')
      return
    }

    setSubmitting(true)
    try {
      const registeredUser = await registerUser({
        operator_name: form.get('operator_name'),
        email: form.get('email'),
        operator_key: operatorKey,
      })
      setCurrentUser(registeredUser, true)
      setSuccess(true)
      formElement.reset()
    } catch (registrationError) {
      setError(registrationError.message || 'Failed to create operator account.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      eyebrow="Provision operator access"
      title="Create your operator profile."
      description="Set up a secure identity for your team’s kernel and infrastructure workspace."
      footer={<>Already have access? <Link to="/login" className="text-primary transition-colors hover:text-accent">Return to sign in</Link></>}
    >
      <form className="space-y-4" onSubmit={handleSubmit}>
        <label className="block">
          <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Operator name</span>
          <span className="relative block">
            <UserRound className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <input name="operator_name" type="text" autoComplete="name" placeholder="Alex Morgan" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required />
          </span>
        </label>

        <label className="block">
          <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Work email</span>
          <span className="relative block">
            <Mail className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <input name="email" type="email" autoComplete="email" placeholder="operator@company.com" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required />
          </span>
        </label>

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Access key</span>
            <span className="relative block">
              <KeyRound className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <input name="operator_key" type="password" autoComplete="new-password" placeholder="••••••••" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required minLength={8} />
            </span>
          </label>
          <label className="block">
            <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Confirm key</span>
            <input name="confirm_key" type="password" autoComplete="new-password" placeholder="••••••••" className="h-11 w-full rounded-md border border-input bg-background/60 px-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required minLength={8} />
          </label>
        </div>

        <label className="flex items-start gap-2 pt-1 text-xs leading-5 text-muted-foreground">
          <input type="checkbox" className="mt-1 size-3.5 shrink-0 accent-primary" required />
          <span>I agree to the operator access policy and understand that actions are recorded in the security audit log.</span>
        </label>

        {error && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive">{error}</p>}
        {success && <p role="status" className="rounded-md border border-primary/20 bg-primary/5 px-3 py-2 font-mono text-xs text-primary">Operator account created. You can now sign in.</p>}

        <button type="submit" disabled={submitting} className="flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground transition-all hover:bg-primary/90 hover:shadow-glow-primary disabled:cursor-not-allowed disabled:opacity-60">
          {submitting ? 'Creating account...' : 'Create operator profile'} <ArrowRight className="size-4" />
        </button>
      </form>
    </AuthLayout>
  )
}
