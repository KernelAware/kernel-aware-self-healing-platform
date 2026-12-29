import React from 'react'
import { Link } from 'react-router-dom'
import ThemeToggle from '@/components/ThemeToggle'
import { Activity, CheckCircle2, CircleDot, ShieldCheck, Terminal } from 'lucide-react'

const telemetry = [
  ['KERNEL', '6.8.0-31-generic'],
  ['UPTIME', '42d 18h 09m'],
  ['NODES', '08 / 08 ONLINE'],
]

export default function AuthLayout({ eyebrow, title, description, children, footer }) {
  return (
    <main className="relative min-h-screen overflow-hidden bg-background bg-canvas text-foreground">
      <div className="pointer-events-none absolute inset-0 opacity-40 [background-image:linear-gradient(var(--border)_1px,transparent_1px),linear-gradient(90deg,var(--border)_1px,transparent_1px)] [background-size:48px_48px]" />
      <div className="pointer-events-none absolute -left-32 top-1/4 size-96 rounded-full bg-primary/10 blur-3xl" />
      <div className="pointer-events-none absolute -right-40 bottom-0 size-[32rem] rounded-full bg-accent/10 blur-3xl" />

      <div className="relative mx-auto flex min-h-screen w-full max-w-7xl flex-col px-5 py-6 sm:px-8 lg:px-12">
        <header className="flex items-center justify-between border-b border-border pb-5">
          <Link to="/login" className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-md border border-sidebar-primary/25 bg-sidebar-primary/10 text-sidebar-primary">
              <Terminal className="size-5" />
            </span>
            <span className="leading-tight">
              <span className="block text-sm font-semibold tracking-tight">Autonomous Shell</span>
              <span className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">KernelSentinel AI</span>
            </span>
          </Link>

          <div className="flex items-center gap-4">
            <div className="hidden items-center gap-2 font-mono text-[11px] uppercase tracking-widest text-muted-foreground sm:flex">
              <CircleDot className="size-3 text-primary" />
              Secure operator gateway
            </div>
            <ThemeToggle />
          </div>
        </header>

        <div className="grid flex-1 items-center gap-14 py-12 lg:grid-cols-[minmax(0,1fr)_minmax(420px,500px)] lg:gap-24">
          <section className="hidden max-w-xl lg:block">
            <div className="mb-7 flex items-center gap-2 font-mono text-xs uppercase tracking-[0.22em] text-primary">
              <Activity className="size-4" />
              Infrastructure intelligence
            </div>
            <h1 className="max-w-lg text-5xl font-semibold leading-[1.05] tracking-tight xl:text-6xl">
              Keep every <span className="text-primary">system signal</span> in view.
            </h1>
            <p className="mt-6 max-w-lg text-base leading-7 text-muted-foreground">
              Kernel-aware observability and autonomous recovery for the infrastructure that keeps your business moving.
            </p>

            <div className="mt-12 grid grid-cols-3 border-y border-border py-5">
              {telemetry.map(([label, value]) => (
                <div key={label} className="border-r border-border px-4 first:pl-0 last:border-0">
                  <p className="text-[11px] tracking-widest text-muted-foreground">{label}</p>
                  <p className="mt-2 font-mono text-xs text-foreground">{value}</p>
                </div>
              ))}
            </div>

            <div className="mt-8 flex items-center gap-3 font-mono text-xs text-muted-foreground">
              <CheckCircle2 className="size-4 text-primary" />
              All critical services operating within policy
            </div>
          </section>

          <section className="w-full">
            <div className="rounded-xl border border-border bg-card/95 p-6 shadow-popover backdrop-blur sm:p-8">
              <div className="mb-8">
                <div className="mb-3 flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-primary">
                  <ShieldCheck className="size-3.5" />
                  {eyebrow}
                </div>
                <h2 className="text-2xl font-semibold tracking-tight">{title}</h2>
                <p className="mt-2 text-sm leading-6 text-muted-foreground">{description}</p>
              </div>
              {children}
            </div>
            <p className="mt-5 text-center text-xs text-muted-foreground">{footer}</p>
          </section>
        </div>

        <footer className="flex items-center justify-between border-t border-border pt-5 font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
          <span>KAISP // Access Control</span>
          <span>v.4.2.0-alpha</span>
        </footer>
      </div>
    </main>
  )
}
