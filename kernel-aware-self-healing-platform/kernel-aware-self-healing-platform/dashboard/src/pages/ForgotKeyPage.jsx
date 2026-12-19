import React, { useState } from 'react'
import { ArrowLeft, ArrowRight, CheckCircle2, Hash, KeyRound, Mail, RefreshCw } from 'lucide-react'
import { Link } from 'react-router-dom'
import AuthLayout from '@/components/auth/AuthLayout'
import { completePasswordReset, requestPasswordReset, verifyPasswordResetCode } from '@/services/api'

function RecoverySteps({ currentStep }) {
  const steps = ['Email', 'Verify code', 'Complete']

  return (
    <div className="mb-8 flex items-center gap-2">
      {steps.map((label, index) => {
        const step = index + 1
        const active = step === currentStep
        const complete = step < currentStep

        return (
          <React.Fragment key={label}>
            <div className="flex items-center gap-2">
              <span className={`flex size-6 items-center justify-center rounded-full font-mono text-[10px] ${complete || active ? 'bg-primary text-primary-foreground' : 'border border-border text-muted-foreground'}`}>
                {complete ? '✓' : step}
              </span>
              <span className={`hidden font-mono text-[10px] uppercase tracking-wider sm:inline ${active ? 'text-foreground' : 'text-muted-foreground'}`}>
                {label}
              </span>
            </div>
            {step < steps.length && <span className={`h-px flex-1 ${complete ? 'bg-primary/60' : 'bg-border'}`} />}
          </React.Fragment>
        )
      })}
    </div>
  )
}

export default function ForgotKeyPage() {
  const [step, setStep] = useState(1)
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [resetToken, setResetToken] = useState('')
  const [passwordUpdated, setPasswordUpdated] = useState(false)
  const [error, setError] = useState('')
  const [resent, setResent] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  async function handleEmailSubmit(event) {
    event.preventDefault()
    setError('')
    setResent(false)
    setSubmitting(true)
    try {
      await requestPasswordReset(email)
      setStep(2)
    } catch (requestError) {
      setError(requestError.message || 'Failed to send the verification code.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleCodeSubmit(event) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      const result = await verifyPasswordResetCode({ email, code })
      setResetToken(result.reset_token)
      setStep(3)
    } catch (verifyError) {
      setError(verifyError.message || 'The verification code could not be verified.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleResend() {
    setError('')
    setCode('')
    setSubmitting(true)
    try {
      await requestPasswordReset(email)
      setResent(true)
    } catch (requestError) {
      setError(requestError.message || 'Failed to resend the verification code.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handlePasswordSubmit(event) {
    event.preventDefault()
    setError('')

    if (newPassword !== confirmPassword) {
      setError('Passwords do not match. Enter the same password in both fields.')
      return
    }

    setSubmitting(true)
    try {
      await completePasswordReset({ email, reset_token: resetToken, new_password: newPassword })
      setPasswordUpdated(true)
    } catch (resetError) {
      setError(resetError.message || 'Failed to update your password.')
    } finally {
      setSubmitting(false)
    }
  }

  const title = step === 1
    ? 'Recover your password.'
    : step === 2
      ? 'Confirm your one-time code.'
      : passwordUpdated
        ? 'Password reset successfully.'
        : 'Set your new password.'

  const description = step === 1
    ? 'Enter the email address associated with your operator profile.'
    : step === 2
      ? `We sent a six-digit verification code to ${email}. Enter it below to continue.`
      : passwordUpdated
        ? 'Your new password is ready. Use it the next time you sign in.'
        : 'Your email address has been confirmed. Create a strong new password for this account.'

  return (
    <AuthLayout
      eyebrow="Password recovery"
      title={title}
      description={description}
      footer={<>Remember your password? <Link to="/login" className="text-primary transition-colors hover:text-accent">Return to sign in</Link></>}
    >
      <RecoverySteps currentStep={step} />

      {step === 1 && (
        <form className="space-y-5" onSubmit={handleEmailSubmit}>
          <label className="block">
            <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Operator email</span>
            <span className="relative block">
              <Mail className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <input name="email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" placeholder="operator@company.com" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required />
            </span>
          </label>

          {error && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive">{error}</p>}
          <button type="submit" disabled={submitting} className="flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground transition-all hover:bg-primary/90 hover:shadow-glow-primary disabled:cursor-not-allowed disabled:opacity-60">
            {submitting ? 'Sending code...' : 'Send one-time code'} <ArrowRight className="size-4" />
          </button>

          <Link to="/login" className="flex items-center justify-center gap-2 font-mono text-xs text-muted-foreground transition-colors hover:text-foreground">
            <ArrowLeft className="size-3.5" /> Back to sign in
          </Link>
        </form>
      )}

      {step === 2 && (
        <form className="space-y-5" onSubmit={handleCodeSubmit}>
          <label className="block">
            <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">One-time verification code</span>
            <span className="relative block">
              <Hash className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <input name="code" type="text" value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, '').slice(0, 6))} autoComplete="one-time-code" inputMode="numeric" placeholder="000000" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 font-mono text-sm tracking-[0.35em] text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required pattern="[0-9]{6}" />
            </span>
          </label>

          {error && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive">{error}</p>}
          <button type="submit" disabled={submitting} className="flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground transition-all hover:bg-primary/90 hover:shadow-glow-primary disabled:cursor-not-allowed disabled:opacity-60">
            {submitting ? 'Verifying code...' : 'Confirm code'} <CheckCircle2 className="size-4" />
          </button>

          <div className="flex items-center justify-between gap-4">
            <button type="button" onClick={() => setStep(1)} className="flex items-center gap-2 font-mono text-xs text-muted-foreground transition-colors hover:text-foreground">
              <ArrowLeft className="size-3.5" /> Change email
            </button>
            <button type="button" disabled={submitting} onClick={handleResend} className="flex items-center gap-2 font-mono text-xs text-primary transition-colors hover:text-accent disabled:cursor-not-allowed disabled:opacity-60">
              <RefreshCw className="size-3.5" /> {resent ? 'Request received' : 'Resend code'}
            </button>
          </div>
        </form>
      )}

      {step === 3 && (
        passwordUpdated ? (
          <div className="space-y-5">
            <div className="flex gap-3 rounded-md border border-primary/20 bg-primary/5 p-4">
              <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-primary" />
              <div>
                <p className="text-sm font-medium text-foreground">Verification complete</p>
                <p className="mt-1 text-xs leading-5 text-muted-foreground">The one-time code for {email} was confirmed successfully.</p>
              </div>
            </div>
            <Link to="/login" className="flex h-11 w-full items-center justify-center gap-2 rounded-md border border-border font-mono text-xs uppercase tracking-wider text-foreground transition-colors hover:bg-secondary">
              Back to sign in <ArrowLeft className="size-4" />
            </Link>
          </div>
        ) : (
          <form className="space-y-5" onSubmit={handlePasswordSubmit}>
            <label className="block">
              <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Enter new password</span>
              <span className="relative block">
                <KeyRound className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  name="newPassword"
                  type="password"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  autoComplete="new-password"
                  placeholder="••••••••"
                  minLength={8}
                  className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring"
                  required
                />
              </span>
            </label>

            <label className="block">
              <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Confirm password</span>
              <span className="relative block">
                <KeyRound className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  name="confirmPassword"
                  type="password"
                  value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)}
                  autoComplete="new-password"
                  placeholder="••••••••"
                  minLength={8}
                  className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring"
                  required
                />
              </span>
            </label>

            {error && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 font-mono text-xs text-destructive">{error}</p>}

            <button type="submit" disabled={submitting} className="flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground transition-all hover:bg-primary/90 hover:shadow-glow-primary disabled:cursor-not-allowed disabled:opacity-60">
              {submitting ? 'Updating password...' : 'Update password'} <CheckCircle2 className="size-4" />
            </button>

            <Link to="/login" className="flex items-center justify-center gap-2 font-mono text-xs text-muted-foreground transition-colors hover:text-foreground">
              <ArrowLeft className="size-3.5" /> Back to sign in
            </Link>
          </form>
        )
      )}
    </AuthLayout>
  )
}
