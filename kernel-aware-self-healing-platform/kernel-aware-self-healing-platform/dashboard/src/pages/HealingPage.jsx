import React, { useRef, useState } from 'react'
import { RotateCw } from 'lucide-react'
import { ActionButton, PageHeader } from '@/components/kit'
import ApprovalQueue from '@/components/healing/ApprovalQueue'
import HealingHistoryTable from '@/components/healing/HealingHistoryTable'
import HealingLoop from '@/components/healing/HealingLoop'
import HealingProgressTracker from '@/components/healing/HealingProgressTracker'
import SupportedActionsList from '@/components/healing/SupportedActionsList'
import { useHealing } from '@/hooks/useHealing'

const SOURCE_NAMES = {
  openIncidents: 'open incidents',
  resolvedIncidents: 'resolved incidents',
  rules: 'rules',
  settings: 'healing settings',
  audit: 'healing history',
  engines: 'engine status',
  readiness: 'analytics status',
}

export default function HealingPage() {
  const healing = useHealing()
  const { queue, history, incidents, rules, settings, runs, audit, openIncidents, resolvedIncidents } = healing
  const [pickedId, setPickedId] = useState(null)
  const operationRef = useRef(null)

  // Until the operator picks one, show the first incident of the queue.
  const selectedId = pickedId ?? queue?.[0]?.incident.id
  const incident = incidents.find(({ id }) => id === selectedId)
  const rule = rules.data?.find(item => item.rule.id === incident?.rule_id)
  const failed = Object.keys(SOURCE_NAMES).filter(key => healing[key].error)

  const showIncident = id => {
    setPickedId(id)
    operationRef.current?.scrollIntoView({ block: 'nearest' })
  }

  return (
    <>
      <PageHeader
        title="Self-Healing Status"
        description="Follow each problem from detection to recovery. A healing action runs only after an operator approves it."
        actions={<ActionButton icon={RotateCw} onClick={healing.refreshAll}>Refresh</ActionButton>}
      />

      <div className="space-y-4">
        {failed.length > 0 && (
          <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/5 px-4 py-3 font-mono text-xs text-destructive">
            Could not refresh: {failed.map(key => SOURCE_NAMES[key]).join(', ')}. Some values may be missing or out of date.
          </p>
        )}

        <HealingLoop healing={healing} />

        <div ref={operationRef} className="grid scroll-mt-4 grid-cols-1 gap-4 lg:grid-cols-3">
          <ApprovalQueue queue={queue} failed={openIncidents.error || rules.error} selectedId={selectedId} onSelect={setPickedId} />
          <HealingProgressTracker
            incident={incident}
            rule={rule}
            settings={settings.data}
            run={runs[selectedId]}
            request={history?.find(row => row.incidentId === selectedId)}
            loading={!queue}
            onRun={(...args) => {
              // Keep this incident on screen while the queue changes around it.
              setPickedId(args[0].id)
              healing.runAction(...args)
            }}
          />
        </div>

        <SupportedActionsList settings={settings} rules={rules} />
        <HealingHistoryTable history={history} error={audit.error || openIncidents.error || resolvedIncidents.error} onSelect={showIncident} />
      </div>
    </>
  )
}
