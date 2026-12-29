import React, { useCallback, useEffect, useState } from 'react'
import { ActionButton, PageHeader } from '@/components/kit'
import AuditTab from '@/components/settings/AuditTab'
import DisplayTab from '@/components/settings/DisplayTab'
import HealingTab from '@/components/settings/HealingTab'
import HealthTab from '@/components/settings/HealthTab'
import NotificationsTab from '@/components/settings/NotificationsTab'
import { getCurrentUserRole, ROLES } from '@/services/auth'
import { getSettings, saveSettings } from '@/services/settings'
import { cn } from '@/utils/cn'

// Tabs with a form are named after their settings section in the backend.
const TABS = [
  { id: 'healing', label: 'Self-healing', Form: HealingTab },
  { id: 'notifications', label: 'Notifications', Form: NotificationsTab },
  { id: 'display', label: 'Display & storage', Form: DisplayTab },
  { id: 'health', label: 'Platform health', View: HealthTab },
  { id: 'audit', label: 'Audit log', View: AuditTab },
]

export default function SettingsPage() {
  const role = getCurrentUserRole()
  const isAdministrator = role === ROLES.ADMINISTRATOR
  const tabs = role === ROLES.VIEWER ? TABS.filter(tab => tab.id !== 'audit') : TABS

  const [activeId, setActiveId] = useState('healing')
  const [saved, setSaved] = useState(null)
  const [draft, setDraft] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState(null)

  const load = useCallback(() => {
    setLoadError('')
    getSettings()
      .then(settings => {
        setSaved(settings)
        setDraft(settings)
      })
      .catch(error => setLoadError(error.message))
  }, [])

  useEffect(load, [load])

  const { Form, View } = tabs.find(tab => tab.id === activeId)
  const isDirty = id => Boolean(draft?.[id]) && JSON.stringify(draft[id]) !== JSON.stringify(saved[id])
  const dirty = isDirty(activeId)

  const change = changes => {
    setNotice(null)
    setDraft(current => ({ ...current, [activeId]: { ...current[activeId], ...changes } }))
  }

  const discard = () => {
    setNotice(null)
    setDraft(current => ({ ...current, [activeId]: saved[activeId] }))
  }

  const save = async () => {
    const section = activeId
    setSaving(true)
    setNotice(null)
    try {
      const stored = await saveSettings(section, draft[section])
      setSaved(current => ({ ...current, [section]: stored }))
      setDraft(current => ({ ...current, [section]: stored }))
      setNotice({ text: 'Saved. The change applies now.' })
    } catch (error) {
      setNotice({ error: error.message })
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <PageHeader title="System Settings" description="Controls that apply to the whole platform." />

      <nav aria-label="Settings sections" className="mb-6 flex gap-5 overflow-x-auto border-b border-border">
        {tabs.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            aria-current={id === activeId ? 'page' : undefined}
            disabled={saving}
            onClick={() => {
              setActiveId(id)
              setNotice(null)
            }}
            className={cn(
              'shrink-0 border-b-2 px-1 pb-3 pt-1 text-[13px] font-medium transition-colors cursor-pointer',
              id === activeId ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-foreground',
            )}
          >
            {label}
            {isDirty(id) && <span className="ml-1.5 text-warning" title="Unsaved changes">●</span>}
          </button>
        ))}
      </nav>

      {View && <View />}

      {Form && loadError && (
        <div role="alert" className="flex items-center justify-between gap-3 rounded-md border border-destructive/40 bg-destructive/5 px-4 py-3 text-sm text-destructive">
          Settings could not be loaded. {loadError}
          <ActionButton onClick={load}>Try again</ActionButton>
        </div>
      )}
      {Form && !loadError && !draft && <p className="text-sm text-muted-foreground">Loading settings…</p>}

      {Form && draft && (
        <>
          {!isAdministrator && (
            <p className="mb-4 rounded-md border border-border bg-card px-4 py-3 text-sm text-muted-foreground">
              Only administrators can change these settings.
            </p>
          )}
          <Form value={draft[activeId]} onChange={change} disabled={!isAdministrator || saving} isAdministrator={isAdministrator} />

          {isAdministrator && (dirty || notice) && (
            <div className="sticky bottom-0 z-10 mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-card px-4 py-3 shadow-popover">
              <p role="status" className={cn('text-sm', notice?.error ? 'text-destructive' : notice ? 'text-primary' : 'text-muted-foreground')}>
                {notice?.error || notice?.text || 'You have unsaved changes.'}
              </p>
              {dirty && (
                <div className="flex gap-2">
                  <ActionButton onClick={discard} disabled={saving}>Discard</ActionButton>
                  <ActionButton variant="primary" onClick={save} disabled={saving}>{saving ? 'Saving…' : 'Save changes'}</ActionButton>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </>
  )
}
