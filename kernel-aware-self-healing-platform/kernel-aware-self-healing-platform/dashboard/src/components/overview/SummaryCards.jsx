import React from 'react'
import { CircleCheck, FileCog, ShieldCheck, TriangleAlert } from 'lucide-react'
import { StatCard } from '@/components/kit'
import { isCritical, isToday } from '@/services/overview'

export default function SummaryCards({ openIncidents, resolvedIncidents, rules }) {
  const open = openIncidents.data
  const critical = open?.filter(isCritical).length
  const resolvedToday = resolvedIncidents.data?.filter(incident => isToday(incident.resolved_at)).length
  const enabled = rules.data?.filter(({ rule }) => rule.status === 'ENABLED').length

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard
        label="Open Incidents"
        value={open?.length ?? '—'}
        tone={open?.length ? 'warning' : 'neutral'}
        icon={TriangleAlert}
        hint={hint(openIncidents, open?.length ? 'Awaiting resolution' : 'No open incidents')}
      />
      <StatCard
        label="Critical"
        value={critical ?? '—'}
        tone={critical ? 'danger' : 'neutral'}
        icon={ShieldCheck}
        hint={hint(openIncidents, critical ? 'Needs immediate action' : 'No critical incidents')}
      />
      <StatCard
        label="Resolved Today"
        value={resolvedToday ?? '—'}
        tone={resolvedToday ? 'success' : 'neutral'}
        icon={CircleCheck}
        hint={hint(resolvedIncidents, 'Since midnight')}
      />
      <StatCard
        label="Active Rules"
        value={enabled ?? '—'}
        unit={rules.data ? `of ${rules.data.length}` : undefined}
        tone="info"
        icon={FileCog}
        hint={hint(rules, 'Monitoring policies enabled')}
      />
    </div>
  )
}

function hint({ data, error }, text) {
  if (data) return text
  return error ? 'Unavailable' : 'Loading…'
}
