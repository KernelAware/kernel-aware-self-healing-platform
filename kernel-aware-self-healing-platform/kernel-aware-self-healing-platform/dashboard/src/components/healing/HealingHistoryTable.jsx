import React, { useState } from 'react'
import { Download, History } from 'lucide-react'
import { ActionButton, Panel, PanelHeader, StatusBadge } from '@/components/kit'
import { actionLabel, formatSeconds, historyCsv, OUTCOMES } from '@/services/healing'

const PAGE = 10

function download(rows) {
  const url = URL.createObjectURL(new Blob([historyCsv(rows)], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `healing-history-${new Date().toISOString().slice(0, 10)}.csv`
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const requestedTime = value => new Date(value).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' })

export default function HealingHistoryTable({ history, error, onSelect }) {
  const [shown, setShown] = useState(PAGE)
  const rows = history || []

  return (
    <Panel className="overflow-hidden">
      <PanelHeader
        title="Healing History"
        icon={History}
        action={<ActionButton icon={Download} className="h-8" disabled={!rows.length} onClick={() => download(rows)}>Export CSV</ActionButton>}
      />
      {!rows.length ? (
        <p className="border-t border-border px-4 py-8 text-center text-sm text-muted-foreground">
          {history ? 'No healing action has been requested yet.' : error ? `Healing history unavailable. ${error}` : 'Loading healing history…'}
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-sm">
            <thead>
              <tr className="border-y border-border text-left font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                <th className="px-4 py-2.5 font-medium">Requested</th>
                <th className="px-4 py-2.5 font-medium">Action</th>
                <th className="px-4 py-2.5 font-medium">Target</th>
                <th className="px-4 py-2.5 font-medium">Incident</th>
                <th className="px-4 py-2.5 font-medium">Time to recovery</th>
                <th className="px-4 py-2.5 text-right font-medium">Outcome</th>
              </tr>
            </thead>
            <tbody className="text-xs">
              {rows.slice(0, shown).map(row => {
                const [tone, label] = OUTCOMES[row.outcome]
                return (
                  <tr key={row.id} className="border-b border-border/60 last:border-0 hover:bg-secondary/40">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-muted-foreground">{requestedTime(row.requestedAt)}</td>
                    <td className="whitespace-nowrap px-4 py-3 font-medium text-foreground">{actionLabel(row.action)}</td>
                    <td className="max-w-64 truncate px-4 py-3 font-mono text-muted-foreground" title={row.target}>{row.target}</td>
                    <td className="px-4 py-3 font-mono">
                      {row.outcome === 'unknown'
                        ? <span className="text-muted-foreground">{row.incidentId || '—'}</span>
                        : <button type="button" className="text-accent hover:underline cursor-pointer" onClick={() => onSelect(row.incidentId)}>{row.incidentId}</button>}
                    </td>
                    <td className="px-4 py-3 font-mono tabular-nums text-foreground">{formatSeconds(row.recoverySeconds)}</td>
                    <td className="px-4 py-3 text-right"><StatusBadge tone={tone}>{label}</StatusBadge></td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {rows.length > shown && (
        <div className="border-t border-border p-3 text-center">
          <ActionButton variant="ghost" onClick={() => setShown(count => count + PAGE)}>Show more ({rows.length - shown})</ActionButton>
        </div>
      )}
    </Panel>
  )
}
