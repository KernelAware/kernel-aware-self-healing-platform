import React from 'react'
import { ListChecks, WandSparkles } from 'lucide-react'
import { NumberInput, Row, Section, Toggle } from '@/components/settings/fields'

const ACTIONS = [
  ['restart-service', 'Restart service', 'Restarts a system service.'],
  ['start-service', 'Start service', 'Starts a stopped service.'],
  ['stop-service', 'Stop service', 'Stops a running service.'],
  ['kill-process', 'Kill process', 'Ends a process. Every non-script action on a process incident does this, even "restart".'],
  ['run-script', 'Run script', 'Runs a rule’s script as root on the target.'],
  ['run-command', 'Run command', 'Runs an operator’s command as root on the target.'],
  ['run-automation', 'Run automation', 'Runs a rule’s automation script as root on the target.'],
  ['send-notification', 'Send notification', 'Sends a message without changing the target.'],
]

export default function HealingTab({ value, onChange, disabled }) {
  const toggleAction = (id, allowed) => onChange({
    allowed_actions: allowed
      ? [...value.allowed_actions, id]
      : value.allowed_actions.filter(action => action !== id),
  })

  return (
    <div className="space-y-4">
      <Section title="Self-Healing" icon={WandSparkles}>
        <Row label="Allow healing actions" hint="When off, the backend refuses every healing action. Monitoring and alerts continue.">
          <Toggle label="Allow healing actions" checked={value.enabled} onChange={enabled => onChange({ enabled })} disabled={disabled} />
        </Row>
        <Row label="Cooldown" hint="How long to wait before the same action can run again on the same target. 0 means no wait.">
          <NumberInput label="Cooldown in minutes" min={0} max={1440} value={value.cooldown_minutes} onChange={cooldown_minutes => onChange({ cooldown_minutes })} disabled={disabled} />
          <span className="text-xs text-muted-foreground">minutes</span>
        </Row>
      </Section>

      <Section title="Allowed Actions" icon={ListChecks} description="Actions that are off are refused, even when a rule includes them.">
        {ACTIONS.map(([id, label, hint]) => (
          <Row key={id} label={label} hint={hint}>
            <Toggle label={label} checked={value.allowed_actions.includes(id)} onChange={allowed => toggleAction(id, allowed)} disabled={disabled || !value.enabled} />
          </Row>
        ))}
      </Section>
    </div>
  )
}
