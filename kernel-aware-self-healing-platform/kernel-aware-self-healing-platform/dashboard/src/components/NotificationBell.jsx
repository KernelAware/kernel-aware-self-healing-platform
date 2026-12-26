import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bell } from 'lucide-react'
import { StatusBadge } from '@/components/kit'
import { getOpenIncidents } from '@/services/api'
import { getCurrentUserId } from '@/services/auth'
import { conditionText, formatAge, newestFirst, openedTime, severityTone } from '@/services/overview'
import { getConfiguredSystemId } from '@/services/system'
import { wsBroker } from '@/services/websocket'
import { cn } from '@/utils/cn'

const POLL_MS = 60000
const MAX_ROWS = 20

// Each operator has their own "last seen" time for each system.
const seenKey = () => `kaisp.notifications.seen.${getCurrentUserId()}.${getConfiguredSystemId()}`
const readSeen = () => Number(window.localStorage.getItem(seenKey())) || 0

export default function NotificationBell() {
  const [incidents, setIncidents] = useState(null)
  const [error, setError] = useState(false)
  const [open, setOpen] = useState(false)
  const [seenAt, setSeenAt] = useState(readSeen)
  // Alerts newer than this stay marked as new while the list is open.
  const [newSince, setNewSince] = useState(0)
  const container = useRef(null)
  const button = useRef(null)

  const load = useCallback(async () => {
    try {
      const rows = newestFirst(await getOpenIncidents())
      setIncidents(rows)
      setSeenAt(readSeen())
      setError(false)
    } catch {
      setError(true)
    }
  }, [])

  // Poll, and refresh soon after a live change; a burst causes one refresh.
  useEffect(() => {
    let timer = null
    load()
    const poll = setInterval(load, POLL_MS)
    wsBroker.connect(getConfiguredSystemId())
    const unsubscribe = wsBroker.subscribe(message => {
      if (message?.type !== 'incident_update' || timer) return
      timer = setTimeout(() => {
        timer = null
        load()
      }, 1000)
    })
    return () => {
      unsubscribe()
      clearInterval(poll)
      clearTimeout(timer)
    }
  }, [load])

  // Everything listed while the panel is open counts as seen.
  useEffect(() => {
    if (!open || !incidents?.length) return
    const newest = openedTime(incidents[0])
    if (newest > readSeen()) window.localStorage.setItem(seenKey(), String(newest))
    setSeenAt(readSeen())
  }, [open, incidents])

  useEffect(() => {
    if (!open) return undefined
    const onPointerDown = event => {
      if (!container.current?.contains(event.target)) setOpen(false)
    }
    const onKeyDown = event => {
      if (event.key !== 'Escape') return
      setOpen(false)
      button.current?.focus()
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  const toggle = () => {
    if (!open) {
      setNewSince(readSeen())
      load()
    }
    setOpen(!open)
  }

  const rows = incidents || []
  const unread = rows.filter(incident => openedTime(incident) > seenAt).length

  return (
    <div ref={container} className="relative">
      <button
        ref={button}
        type="button"
        onClick={toggle}
        aria-expanded={open}
        aria-controls="notification-panel"
        aria-label={unread ? `Notifications, ${unread} new` : 'Notifications'}
        className={cn(
          'relative flex size-9 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground cursor-pointer',
          open && 'bg-secondary text-foreground',
        )}
      >
        <Bell className="size-4" />
        {unread > 0 && (
          <span className="absolute right-0 top-0 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 font-mono text-[10px] font-bold text-destructive-foreground">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>

      {open && (
        <section
          id="notification-panel"
          aria-label="Notifications"
          className="absolute right-0 top-full z-50 mt-2 w-96 max-w-[calc(100vw-2rem)] whitespace-normal overflow-hidden rounded-lg border border-border bg-card shadow-popover"
        >
          <div className="flex items-center justify-between border-b border-border px-4 py-3">
            <h2 className="text-sm font-semibold text-foreground">Notifications</h2>
            {incidents && <span className="font-mono text-xs text-muted-foreground">{rows.length} open</span>}
          </div>

          {error && (
            <p role="alert" className="border-b border-border px-4 py-2 text-xs text-destructive">
              Could not refresh alerts.
            </p>
          )}

          {rows.length === 0 ? (
            !error && (
              <p className="px-4 py-8 text-center text-sm text-muted-foreground">
                {incidents ? 'No open alerts.' : 'Loading alerts…'}
              </p>
            )
          ) : (
            <ul className="max-h-96 divide-y divide-border overflow-y-auto">
              {rows.slice(0, MAX_ROWS).map(incident => {
                const isNew = openedTime(incident) > newSince
                return (
                  <li key={incident.id}>
                    <Link
                      to="/alerts"
                      onClick={() => setOpen(false)}
                      className={cn('block px-4 py-3 transition-colors hover:bg-secondary', isNew && 'bg-primary/5')}
                    >
                      <div className="flex items-center gap-2">
                        <StatusBadge tone={severityTone(incident.severity)}>{incident.severity}</StatusBadge>
                        {isNew && <span className="font-mono text-[10px] uppercase text-primary">New</span>}
                        <span className="ml-auto shrink-0 font-mono text-xs text-muted-foreground">
                          {formatAge(incident.opened_at)}
                        </span>
                      </div>
                      <p className="mt-1.5 truncate text-sm font-medium text-foreground">
                        {incident.detail?.title || incident.metric}
                      </p>
                      <p className="font-mono mt-0.5 break-words text-xs text-muted-foreground">{conditionText(incident)}</p>
                    </Link>
                  </li>
                )
              })}
            </ul>
          )}

          <Link
            to="/alerts"
            onClick={() => setOpen(false)}
            className="block border-t border-border px-4 py-3 text-center font-mono text-xs text-accent hover:underline"
          >
            {rows.length > MAX_ROWS ? `View all ${rows.length} alerts` : 'View all alerts'}
          </Link>
        </section>
      )}
    </div>
  )
}
