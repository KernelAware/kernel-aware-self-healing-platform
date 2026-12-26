import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Settings, Search, CircleUser } from 'lucide-react'
import { Dot } from '@/components/kit'
import NotificationBell from '@/components/NotificationBell'
import ThemeToggle from '@/components/ThemeToggle'

export default function Navbar() {
  const [now, setNow] = useState(null)

  useEffect(() => {
    setNow(new Date())
    const t = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(t)
  }, [])

  const time = now
    ? now.toLocaleTimeString('en-GB', { hour12: false })
    : '--:--:--'
  const date = now
    ? now.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
    : '—'

  return (
    <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center gap-5 whitespace-nowrap border-b border-border bg-sidebar px-6 lg:px-8">
      <div className="flex items-center gap-1.5 text-base font-bold tracking-tight">
        <span className="text-primary">Kernel</span>
        <span className="text-foreground">Sentinel</span>
        <span className="ml-0.5 rounded border border-primary/25 bg-primary/10 px-1.5 py-0.5 text-[11px] leading-none text-primary">AI</span>
      </div>

      <div className="hidden items-center gap-2 border-l border-border pl-5 md:flex">
        <Dot tone="success" className="animate-pulse" />
        <span className="text-xs text-muted-foreground">
          System Status: <span className="font-medium text-primary">Optimal</span>
        </span>
      </div>

      <div className="hidden font-mono text-xs text-muted-foreground xl:block">
        Last Sync: <span className="text-foreground">{time}</span>
        <span aria-hidden="true" className="mx-3 text-input">|</span>
        {date}
      </div>

      <div className="ml-auto flex items-center gap-1">
        <div className="relative mr-2 hidden sm:block">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            type="text"
            placeholder="Kernel Query..."
            className="h-9 w-56 rounded-md xl:w-64 border border-input bg-field pl-9 pr-3 font-mono text-xs text-foreground placeholder:text-muted-foreground focus:border-ring focus:outline-none"
          />
        </div>
        <ThemeToggle />
        <NotificationBell />
        <Link to="/settings" aria-label="Open system settings" className="flex size-9 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground cursor-pointer">
          <Settings className="size-4" />
        </Link>
        <Link to="/profile" aria-label="Open profile and workspace access" className="flex size-9 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground cursor-pointer">
          <CircleUser className="size-4" />
        </Link>
      </div>
    </header>
  )
}
