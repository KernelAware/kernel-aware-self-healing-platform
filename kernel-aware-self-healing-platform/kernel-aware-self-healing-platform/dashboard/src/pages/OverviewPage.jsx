import React from 'react'
import { RotateCw } from 'lucide-react'
import { PageHeader, ActionButton } from '@/components/kit'
import SummaryCards from '@/components/overview/SummaryCards'
import SystemIdentity from '@/components/overview/SystemIdentity'
import NeedsAttention from '@/components/overview/NeedsAttention'
import KernelActivity from '@/components/overview/KernelActivity'
import PlatformStatus from '@/components/overview/PlatformStatus'
import ResourceSnapshot from '@/components/overview/ResourceSnapshot'
import IncidentCategories from '@/components/overview/IncidentCategories'
import { useOverview } from '@/hooks/useOverview'
import { getConfiguredSystemId } from '@/services/system'

const SOURCE_NAMES = {
  metrics: 'live metrics',
  system: 'system details',
  openIncidents: 'open incidents',
  resolvedIncidents: 'resolved incidents',
  rules: 'rules',
  readiness: 'analytics status',
  engines: 'engine status',
  kernel: 'kernel events',
}

export default function OverviewPage() {
  const overview = useOverview()
  const { metrics, system, openIncidents, resolvedIncidents, rules, readiness, engines, kernel } = overview

  const name = system.data?.hostname || `System ${getConfiguredSystemId()}`
  const environment = system.data?.environment
  const failed = Object.keys(SOURCE_NAMES).filter(key => overview[key].error)

  return (
    <>
      <PageHeader
        eyebrow={environment ? `${name} · ${environment}` : name}
        title="Infrastructure Overview"
        description="Current health, open incidents and notable kernel events for this system."
        actions={<ActionButton icon={RotateCw} onClick={overview.refreshAll}>Refresh</ActionButton>}
      />

      <div className="space-y-4">
        {failed.length > 0 && (
          <p
            role="alert"
            className="rounded-md border border-destructive/40 bg-destructive/5 px-4 py-3 font-mono text-xs text-destructive"
          >
            Could not refresh: {failed.map(key => SOURCE_NAMES[key]).join(', ')}. Some values may be missing or out of date.
          </p>
        )}

        <SystemIdentity system={system.data} metrics={metrics.data} />
        <SummaryCards openIncidents={openIncidents} resolvedIncidents={resolvedIncidents} rules={rules} />

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="flex min-w-0 flex-col gap-4 lg:col-span-2">
            <NeedsAttention openIncidents={openIncidents} />
            <KernelActivity kernel={kernel} />
          </div>
          <div className="space-y-4">
            <PlatformStatus metrics={metrics} readiness={readiness} engines={engines} kernel={kernel} />
            <ResourceSnapshot metrics={metrics} />
            <IncidentCategories openIncidents={openIncidents} />
          </div>
        </div>
      </div>
    </>
  )
}
