import React from 'react'
import { ListFilter } from 'lucide-react'
import { Panel, PanelHeader, ProgressBar } from '@/components/kit'
import { countByCategory } from '@/services/overview'

export default function IncidentCategories({ openIncidents }) {
  const { data, error } = openIncidents
  const categories = countByCategory(data || [])
  const max = Math.max(1, ...categories.map(category => category.count))

  return (
    <Panel>
      <PanelHeader title="Open by Category" icon={ListFilter} />
      {data ? (
        <ul className="flex flex-col gap-2.5 p-4 pt-1">
          {categories.map(({ name, count }) => (
            <li key={name} className="flex items-center gap-3 font-mono text-xs">
              <span className="w-20 shrink-0 capitalize text-muted-foreground">{name === 'cpu' ? 'CPU' : name}</span>
              <ProgressBar value={(count / max) * 100} tone="info" />
              <span className="w-8 shrink-0 text-right tabular-nums text-foreground">{count}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="px-4 pb-6 pt-3 text-sm text-muted-foreground">{error ? 'Incidents unavailable.' : 'Loading incidents…'}</p>
      )}
    </Panel>
  )
}
