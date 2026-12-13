import React from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, KeyRound, Mail, UserRound } from 'lucide-react'
import AuthLayout from '@/components/auth/AuthLayout'

export default function RegisterPage() {
  return (
    <AuthLayout
      eyebrow="Provision operator access"
      title="Create your operator profile."
      description="Set up a secure identity for your team’s kernel and infrastructure workspace."
      footer={<>Already have access? <Link to="/login" className="text-primary transition-colors hover:text-accent">Return to sign in</Link></>}
    >
      <form className="space-y-4" onSubmit={(event) => event.preventDefault()}>
        <label className="block">
          <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Operator name</span>
          <span className="relative block">
            <UserRound className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <input type="text" autoComplete="name" placeholder="Alex Morgan" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required />
          </span>
        </label>

        <label className="block">
          <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Work email</span>
          <span className="relative block">
            <Mail className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <input type="email" autoComplete="email" placeholder="operator@company.com" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required />
          </span>
        </label>

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Access key</span>
            <span className="relative block">
              <KeyRound className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <input type="password" autoComplete="new-password" placeholder="••••••••" className="h-11 w-full rounded-md border border-input bg-background/60 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required minLength={8} />
            </span>
          </label>
          <label className="block">
            <span className="mb-2 block font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Confirm key</span>
            <input type="password" autoComplete="new-password" placeholder="••••••••" className="h-11 w-full rounded-md border border-input bg-background/60 px-3 text-sm text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-ring focus:ring-1 focus:ring-ring" required minLength={8} />
          </label>
        </div>

        <label className="flex items-start gap-2 pt-1 text-xs leading-5 text-muted-foreground">
          <input type="checkbox" className="mt-1 size-3.5 shrink-0 accent-primary" required />
          <span>I agree to the operator access policy and understand that actions are recorded in the security audit log.</span>
        </label>

        <button type="submit" className="flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground transition-all hover:bg-primary/90 hover:shadow-glow-primary">
          Create operator profile <ArrowRight className="size-4" />
        </button>
      </form>
    </AuthLayout>
  )
}
