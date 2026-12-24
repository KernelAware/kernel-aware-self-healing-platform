import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bell, Mail, Moon, Plus, Trash2, Wrench } from 'lucide-react'
import { ActionButton, StatusBadge } from '@/components/kit'
import { inputClass, Message, Row, Section, Toggle } from '@/components/settings/fields'
import { getEmailStatus, sendTestEmail } from '@/services/settings'
import { fromLocalInput, toLocalInput, windowState } from '@/services/settingsFormat'
import { cn } from '@/utils/cn'

const TIMEZONES = [...new Set(['UTC', ...Intl.supportedValuesOf('timeZone')])]
const WINDOW_TONES = { 'Active now': 'warning', Scheduled: 'info', Ended: 'muted' }

function EmailSection() {
  const [status, setStatus] = useState(null)
  const [result, setResult] = useState(null)
  const [sending, setSending] = useState(false)

  useEffect(() => {
    getEmailStatus().then(setStatus).catch(error => setResult({ error: error.message }))
  }, [])

  const test = async () => {
    setSending(true)
    setResult(null)
    try {
      const { sent_to } = await sendTestEmail()
      setResult({ text: `Test email sent to ${sent_to}.` })
    } catch (error) {
      setResult({ error: error.message })
    } finally {
      setSending(false)
    }
  }

  return (
    <Section title="Email Delivery" icon={Mail}>
      <Row
        label={status?.configured ? `Sends as ${status.sender}` : 'Email server'}
        hint={status?.configured ? `Through ${status.host}. The server is set in the backend’s environment.` : 'Set the SMTP values in the backend’s environment to send email.'}
      >
        {status && <StatusBadge tone={status.configured ? 'success' : 'warning'}>{status.configured ? 'Configured' : 'Not configured'}</StatusBadge>}
        <ActionButton onClick={test} disabled={sending || !status?.configured} className="disabled:cursor-not-allowed disabled:opacity-50">
          {sending ? 'Sending…' : 'Send me a test'}
        </ActionButton>
      </Row>
      {result && (
        <p role="status" className={cn('px-4 py-3 text-xs', result.error ? 'text-destructive' : 'text-primary')}>
          {result.error || result.text}
        </p>
      )}
    </Section>
  )
}

export default function NotificationsTab({ value, onChange, disabled, isAdministrator }) {
  const quiet = value.quiet_hours
  const windows = value.maintenance_windows
  const setQuiet = changes => onChange({ quiet_hours: { ...quiet, ...changes } })
  const setWindow = (index, changes) => onChange({
    maintenance_windows: windows.map((item, i) => (i === index ? { ...item, ...changes } : item)),
  })
  const addWindow = () => {
    const start = Math.ceil(Date.now() / 3600000) * 3600000
    onChange({
      maintenance_windows: [...windows, {
        name: 'Maintenance',
        starts_at: new Date(start).toISOString(),
        ends_at: new Date(start + 3600000).toISOString(),
      }],
    })
  }

  return (
    <div className="space-y-4">
      <Section
        title="Incident Notifications"
        icon={Bell}
        description={<>These rules apply to email, Slack, Teams, Jira and ServiceNow. Alerts always appear in the dashboard. Channels and recipients are chosen for each rule in the <Link to="/policy" className="text-accent hover:underline">Policy &amp; Rules Engine</Link>.</>}
      >
        <Row label="Send external notifications" hint="When off, nothing leaves the platform for new incidents.">
          <Toggle label="Send external notifications" checked={value.enabled} onChange={enabled => onChange({ enabled })} disabled={disabled} />
        </Row>
        <Row label="Lowest severity to send" hint="Less severe incidents stay in the dashboard only.">
          <select aria-label="Lowest severity to send" value={value.min_severity} onChange={event => onChange({ min_severity: event.target.value })} disabled={disabled} className={inputClass}>
            <option value="all">All severities</option>
            <option value="warning">Warning</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </select>
        </Row>
      </Section>

      <Section title="Quiet Hours" icon={Moon}>
        <Row label="Use quiet hours" hint="Hold back external notifications at the same time every day. They are not sent later.">
          <Toggle label="Use quiet hours" checked={quiet.enabled} onChange={enabled => setQuiet({ enabled })} disabled={disabled} />
        </Row>
        {quiet.enabled && (
          <>
            <Row label="Time">
              <input type="time" aria-label="Quiet hours start" value={quiet.start.slice(0, 5)} onChange={event => setQuiet({ start: event.target.value })} disabled={disabled} className={inputClass} />
              <span className="text-xs text-muted-foreground">to</span>
              <input type="time" aria-label="Quiet hours end" value={quiet.end.slice(0, 5)} onChange={event => setQuiet({ end: event.target.value })} disabled={disabled} className={inputClass} />
              <select aria-label="Quiet hours timezone" value={quiet.timezone} onChange={event => setQuiet({ timezone: event.target.value })} disabled={disabled} className={cn(inputClass, 'w-52')}>
                {!TIMEZONES.includes(quiet.timezone) && <option>{quiet.timezone}</option>}
                {TIMEZONES.map(zone => <option key={zone}>{zone}</option>)}
              </select>
            </Row>
            <Row label="Still send critical incidents">
              <Toggle label="Still send critical incidents" checked={quiet.allow_critical} onChange={allow_critical => setQuiet({ allow_critical })} disabled={disabled} />
            </Row>
          </>
        )}
      </Section>

      <Section
        title="Maintenance Windows"
        icon={Wrench}
        description="During a window no external notifications are sent, including critical ones. Times are in your browser’s timezone."
        action={!disabled && windows.length < 20 && <ActionButton icon={Plus} onClick={addWindow}>Add window</ActionButton>}
      >
        {windows.length === 0 && <Message>No maintenance windows.</Message>}
        {windows.map((item, index) => {
          const state = windowState(item)
          return (
            <div key={index} className="flex flex-wrap items-center gap-2 px-4 py-3">
              <input aria-label="Window name" value={item.name} maxLength={100} onChange={event => setWindow(index, { name: event.target.value })} disabled={disabled} className={cn(inputClass, 'min-w-40 flex-1')} />
              <input type="datetime-local" aria-label="Window start" value={toLocalInput(item.starts_at)} onChange={event => setWindow(index, { starts_at: fromLocalInput(event.target.value) })} disabled={disabled} className={inputClass} />
              <span className="text-xs text-muted-foreground">to</span>
              <input type="datetime-local" aria-label="Window end" value={toLocalInput(item.ends_at)} onChange={event => setWindow(index, { ends_at: fromLocalInput(event.target.value) })} disabled={disabled} className={inputClass} />
              <StatusBadge tone={WINDOW_TONES[state]}>{state}</StatusBadge>
              {!disabled && (
                <button type="button" aria-label={`Remove ${item.name}`} onClick={() => onChange({ maintenance_windows: windows.filter((_, i) => i !== index) })} className="flex size-9 items-center justify-center rounded-md text-muted-foreground hover:bg-secondary hover:text-destructive cursor-pointer">
                  <Trash2 className="size-4" />
                </button>
              )}
            </div>
          )
        })}
      </Section>

      {isAdministrator && <EmailSection />}
    </div>
  )
}
