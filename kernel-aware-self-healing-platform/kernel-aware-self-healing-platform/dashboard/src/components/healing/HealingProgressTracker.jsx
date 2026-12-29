import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { BadgeCheck, BrainCircuit, Play, Radar, ShieldAlert, WandSparkles, Zap } from 'lucide-react'
import { ActionButton, Panel, PanelHeader, StatusBadge } from '@/components/kit'
import { inputClass } from '@/components/settings/fields'
import { actionLabel, blockReason, formatSeconds, incidentPid, remediationActions } from '@/services/healing'
import { conditionText, formatAge } from '@/services/overview'
import { cn } from '@/utils/cn'

const HOUR_MS = 3600 * 1000

const RUN_BADGES = {
  running: ['info', 'Executing'],
  success: ['success', 'Executed'],
  failed: ['danger', 'Failed'],
  unknown: ['warning', 'No result'],
}

const NODE = {
  done: 'border-primary bg-primary text-primary-foreground',
  active: 'border-primary bg-primary-soft text-primary ring-4 ring-primary/15',
  failed: 'border-destructive bg-destructive-soft text-destructive',
  warning: 'border-warning bg-warning-soft text-warning',
  pending: 'border-border bg-card text-muted-foreground',
}

const clock = value => new Date(value).toLocaleString('en-GB', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' })

function buildSteps(incident, run, request) {
  const resolved = Boolean(incident.resolved_at)
  const executed = run?.state === 'success' || (!run && request)
  const execute = {
    running: ['active', 'In progress…'],
    success: ['done', 'Completed'],
    failed: ['failed', 'Did not complete'],
    unknown: ['warning', 'No result received'],
  }[run?.state] || (request ? ['done', `Requested ${formatAge(request.requestedAt)}`] : ['pending', resolved ? 'Not needed' : 'Not started'])

  return [
    { label: 'Detected', icon: Radar, state: 'done', text: formatAge(incident.opened_at) },
    run || request
      ? { label: 'Approved', icon: BrainCircuit, state: 'done', text: actionLabel(run?.action || request.action) }
      : { label: 'Approval', icon: BrainCircuit, state: resolved ? 'pending' : 'active', text: resolved ? 'Not needed' : 'Waiting for you' },
    { label: 'Execution', icon: Zap, state: execute[0], text: execute[1] },
    resolved
      ? { label: 'Recovered', icon: BadgeCheck, state: 'done', text: formatAge(incident.resolved_at) }
      : { label: 'Recovery', icon: BadgeCheck, state: executed ? 'active' : 'pending', text: executed ? 'Waiting for metrics' : 'Pending' },
  ]
}

function Steps({ steps }) {
  return (
    <ol className="grid grid-cols-4">
      {steps.map(({ label, icon: Icon, state, text }, index) => (
        <li key={label} className="relative flex min-w-0 flex-col items-center px-1 text-center">
          {index > 0 && (
            <span aria-hidden="true" className={cn('absolute right-[calc(50%+22px)] top-[21px] h-0.5 w-[calc(100%-44px)]', state === 'pending' ? 'bg-secondary' : 'bg-primary')} />
          )}
          <span className={cn('relative flex size-11 items-center justify-center rounded-xl border', NODE[state])}>
            <Icon className={cn('size-5', state === 'active' && 'motion-safe:animate-pulse')} />
          </span>
          <span className={cn('mt-3 text-xs font-semibold', state === 'pending' ? 'text-muted-foreground' : 'text-foreground')}>{label}</span>
          <span className="mt-0.5 text-[11px] text-muted-foreground">{text}</span>
        </li>
      ))}
    </ol>
  )
}

/** Real events only: the incident's own timeline, then what this page saw happen. */
function buildLog(incident, run, request) {
  const lines = (incident.detail?.rootCause?.timeline || [])
    .filter(item => item.time)
    .map(item => ({ time: item.time, text: [item.label, item.note].filter(Boolean).join('. ') }))
  if (!lines.length) lines.push({ time: incident.opened_at, text: `Incident opened. ${conditionText(incident)}` })
  if (run) {
    lines.push({ time: run.startedAt, text: `${actionLabel(run.action)} approved and sent to the healing engine.` })
    if (run.finishedAt) lines.push({ time: run.finishedAt, text: run.message, state: run.state })
  } else if (request) {
    lines.push({ time: request.requestedAt, text: `${actionLabel(request.action)} requested. The platform does not store its output.` })
  }
  if (incident.resolved_at) lines.push({ time: incident.resolved_at, text: 'Incident resolved.', state: 'success' })
  return lines.sort((a, b) => Date.parse(a.time) - Date.parse(b.time))
}

const LOG_TONE = { success: 'text-primary', failed: 'text-destructive', unknown: 'text-warning' }

function Controls({ incident, rule, settings, running, onRun }) {
  const actions = remediationActions(incident, rule)
  const [action, setAction] = useState(() => actions.find(name => !blockReason(name, incident, settings)) || actions[0])
  const [command, setCommand] = useState('')
  const [confirming, setConfirming] = useState(false)

  if (!actions.length) return <p className="text-sm text-muted-foreground">The rule of this incident no longer has a healing action.</p>

  const blocked = blockReason(action, incident, settings)
  const pid = action === 'kill-process' ? incidentPid(incident) : null
  const stale = pid && Date.now() - Date.parse(incident.updated_at || incident.opened_at) > HOUR_MS
  const needsCommand = action === 'run-command'

  if (confirming && !blocked) {
    return (
      <div role="group" aria-label="Confirm healing action" className="rounded-lg border border-warning/40 bg-warning-soft p-4">
        <p className="flex items-start gap-2 text-sm font-medium text-foreground">
          <ShieldAlert className="mt-0.5 size-4 shrink-0 text-warning" />
          <span className="min-w-0 break-words">
            {actionLabel(action)} on {incident.target}{pid ? ` (PID ${pid})` : ''}?
          </span>
        </p>
        {needsCommand && <pre className="mt-2 max-h-32 overflow-auto whitespace-pre-wrap break-words rounded-md border border-border bg-card p-3 font-mono text-xs">{command}</pre>}
        {stale && (
          <p className="mt-2 text-xs text-warning">
            This process was last seen {formatAge(incident.updated_at || incident.opened_at)}. Its PID may belong to a different process now.
          </p>
        )}
        <p className="mt-2 text-xs text-muted-foreground">This runs on system {incident.system_id} right away and cannot be undone here.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <ActionButton
            variant="primary"
            icon={Play}
            onClick={() => {
              setConfirming(false)
              onRun(incident, action, needsCommand ? command.trim() : undefined)
            }}
          >
            {actionLabel(action)}
          </ActionButton>
          <ActionButton autoFocus onClick={() => setConfirming(false)}>Cancel</ActionButton>
        </div>
      </div>
    )
  }

  return (
    <div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="min-w-52 flex-1 text-xs font-medium text-foreground">
          Healing action
          <select value={action} disabled={running} onChange={event => setAction(event.target.value)} className={cn(inputClass, 'mt-1.5 block w-full')}>
            {actions.map(name => <option key={name} value={name}>{actionLabel(name)}</option>)}
          </select>
        </label>
        <ActionButton variant="primary" icon={Play} disabled={running || Boolean(blocked) || (needsCommand && !command.trim())} onClick={() => setConfirming(true)}>
          {running ? 'Executing…' : 'Review and approve'}
        </ActionButton>
      </div>
      {needsCommand && !blocked && (
        <label className="mt-3 block text-xs font-medium text-foreground">
          Command, run as root on the target
          <textarea
            rows={3}
            value={command}
            disabled={running}
            onChange={event => setCommand(event.target.value)}
            placeholder="systemctl restart nginx"
            className={cn(inputClass, 'mt-1.5 block h-auto w-full py-2')}
          />
        </label>
      )}
      {blocked && <p className="mt-2 text-xs text-warning">{blocked}</p>}
    </div>
  )
}

export default function HealingProgressTracker({ incident, rule, settings, run, request, loading, onRun }) {
  if (!incident) {
    return (
      <Panel className="lg:col-span-2">
        <PanelHeader title="Healing Operation" icon={WandSparkles} className="min-h-[46px]" />
        <div className="flex min-h-72 flex-col items-center justify-center gap-3 px-6 pb-12 text-center">
          <span className="flex size-12 items-center justify-center rounded-xl bg-primary-soft text-primary"><BadgeCheck className="size-6" /></span>
          <p className="text-sm text-muted-foreground">
            {loading ? 'Loading incidents…' : 'Nothing to heal. Incidents with a healing action appear here.'}
          </p>
        </div>
      </Panel>
    )
  }

  const resolved = Boolean(incident.resolved_at)
  const [tone, status] = resolved
    ? ['success', 'Resolved']
    : RUN_BADGES[run?.state] || (request ? ['info', 'Requested'] : ['warning', 'Awaiting approval'])
  const log = buildLog(incident, run, request)

  return (
    <Panel className="min-w-0 lg:col-span-2">
      <PanelHeader title="Healing Operation" icon={WandSparkles} action={<StatusBadge tone={tone}>{status}</StatusBadge>} />
      <div className="space-y-6 border-t border-border p-5">
        <div>
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <h2 className="min-w-0 break-words text-base font-semibold text-foreground">{incident.target}</h2>
            <Link to="/alerts" className="font-mono text-xs text-accent hover:underline">{incident.id}</Link>
          </div>
          <p className="mt-1 break-words font-mono text-xs text-muted-foreground">{conditionText(incident)}</p>
          {run?.state !== 'running' && resolved && request?.recoverySeconds != null && (
            <p className="mt-1 text-xs text-primary">Resolved {formatSeconds(request.recoverySeconds)} after the healing request.</p>
          )}
        </div>

        <Steps steps={buildSteps(incident, run, request)} />

        {!resolved && (
          // A new incident starts with a fresh selection and no open confirmation.
          <Controls key={incident.id} incident={incident} rule={rule} settings={settings} running={run?.state === 'running'} onRun={onRun} />
        )}

        <div role="log" aria-label="Operation log" className="max-h-64 overflow-auto rounded-md border border-border bg-field p-4 font-mono text-xs leading-relaxed">
          {log.map((line, index) => (
            <p key={index} className="flex flex-col gap-x-3 sm:flex-row">
              <span className="shrink-0 tabular-nums text-muted-foreground">{clock(line.time)}</span>
              <span className={cn('min-w-0 break-words', LOG_TONE[line.state] || 'text-foreground/80')}>{line.text}</span>
            </p>
          ))}
          {run?.output && <pre className="mt-2 whitespace-pre-wrap break-words border-t border-border pt-2 text-muted-foreground">{run.output}</pre>}
        </div>
      </div>
    </Panel>
  )
}
