import React from 'react'
import { Panel, PanelHeader } from '@/components/kit'
import { cn } from '@/utils/cn'

export const inputClass =
  'h-9 rounded-md border border-input bg-background px-3 font-mono text-xs text-foreground outline-none focus:border-ring disabled:cursor-not-allowed disabled:opacity-60'

export function Section({ title, icon, description, action, children }) {
  return (
    <Panel>
      <PanelHeader title={title} icon={icon} action={action} />
      {description && <p className="px-4 pb-3 text-sm text-muted-foreground">{description}</p>}
      <div className="divide-y divide-border border-t border-border">{children}</div>
    </Panel>
  )
}

/** A label and hint on the left, the control on the right. */
export function Row({ label, hint, children }) {
  return (
    <div className="flex flex-col gap-3 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="max-w-xl">
        <p className="text-sm font-medium text-foreground">{label}</p>
        {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-2">{children}</div>
    </div>
  )
}

export function Toggle({ label, checked, onChange, disabled }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cn(
        'relative h-6 w-11 rounded-full transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:cursor-not-allowed disabled:opacity-60',
        checked ? 'bg-primary' : 'bg-muted-foreground/40',
      )}
    >
      <span className={cn('absolute left-0.5 top-0.5 size-5 rounded-full bg-white transition-transform', checked && 'translate-x-5')} />
    </button>
  )
}

export function NumberInput({ label, value, onChange, ...props }) {
  return (
    <input
      type="number"
      aria-label={label}
      value={value}
      onChange={event => onChange(event.target.value === '' ? '' : Number(event.target.value))}
      className={cn(inputClass, 'w-24 text-right')}
      {...props}
    />
  )
}

export function Message({ children, className }) {
  return <p className={cn('px-4 py-6 text-sm text-muted-foreground', className)}>{children}</p>
}
