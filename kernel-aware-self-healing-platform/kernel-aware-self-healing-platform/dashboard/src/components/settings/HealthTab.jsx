import React, { useCallback, useEffect, useState } from 'react'
import { Activity, RotateCw } from 'lucide-react'
import { ActionButton, Dot } from '@/components/kit'
import { Message, Row, Section } from '@/components/settings/fields'
import { getPlatformHealth } from '@/services/settings'

export default function HealthTab() {
  const [services, setServices] = useState(null)
  const [error, setError] = useState('')
  const [checkedAt, setCheckedAt] = useState(null)

  const load = useCallback(async () => {
    try {
      setServices(await getPlatformHealth())
      setCheckedAt(new Date())
      setError('')
    } catch (loadError) {
      // Old results would look current, so show none.
      setServices(null)
      setError(loadError.message)
    }
  }, [])

  useEffect(() => {
    load()
    const timer = setInterval(load, 30000)
    return () => clearInterval(timer)
  }, [load])

  const offline = services?.filter(service => !service.online).length
  const summary = services && (offline ? `${offline} of ${services.length} need attention.` : 'Everything is online.')

  return (
    <Section
      title="Platform Health"
      icon={Activity}
      description={services ? `${summary} Checked at ${checkedAt.toLocaleTimeString()}.` : 'Checks whether each service answers the backend.'}
      action={<ActionButton icon={RotateCw} onClick={load}>Check now</ActionButton>}
    >
      {error && <Message className="text-destructive">{error}</Message>}
      {!error && !services && <Message>Checking…</Message>}
      {services?.map(({ name, online, message }) => (
        <Row key={name} label={name}>
          <Dot tone={online ? 'success' : 'danger'} />
          <span className="font-mono text-xs text-foreground">{message}</span>
        </Row>
      ))}
    </Section>
  )
}
