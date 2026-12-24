import React, { useEffect, useState } from 'react'
import { History } from 'lucide-react'
import { Message, Section } from '@/components/settings/fields'
import { getAuditLog } from '@/services/settings'
import { auditLines } from '@/services/settingsFormat'

const SECTION_NAMES = { healing: 'Self-healing', notifications: 'Notifications', display: 'Display & storage' }

export default function AuditTab() {
  const [entries, setEntries] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getAuditLog().then(setEntries).catch(loadError => setError(loadError.message))
  }, [])

  return (
    <Section title="Audit Log" icon={History} description="The latest 50 settings changes and healing requests.">
      {error && <Message className="text-destructive">{error}</Message>}
      {!error && !entries && <Message>Loading…</Message>}
      {entries?.length === 0 && <Message>Nothing recorded yet.</Message>}
      {entries?.map(entry => {
        const settings = entry.action === 'settings_updated'
        return (
          <div key={entry.id} className="px-4 py-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p className="text-sm font-medium text-foreground">
                {settings ? `${SECTION_NAMES[entry.subject] || entry.subject} settings changed` : `Healing requested: ${entry.subject}`}
              </p>
              <p className="font-mono text-xs text-muted-foreground">
                {settings && `${entry.user_name} · `}{new Date(entry.created_at).toLocaleString()}
              </p>
            </div>
            {auditLines(entry).map(line => (
              <p key={line} className="mt-1 break-words font-mono text-xs text-muted-foreground">{line}</p>
            ))}
          </div>
        )
      })}
    </Section>
  )
}
