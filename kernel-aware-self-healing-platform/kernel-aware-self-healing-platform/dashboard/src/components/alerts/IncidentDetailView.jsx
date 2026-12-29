import React from 'react'

import IncidentDetailsResponse from '@/components/alerts/IncidentDetailResponse.jsx'
import OperatorActionRequired from "@/components/alerts/OperatorActionRequired.jsx";
import IncidentTimeline from "@/components/alerts/IncidentTimeline.jsx";


export default function IncidentDetailView({
    timeline ,
    selectIncident,
    selectedIncident,
    approveIncident,
    rejectIncident,
    processingAction,
    ebpfTimeline,
}) {

  return (
    <div className="flex flex-col gap-4 lg:col-span-2">
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">

        <IncidentDetailsResponse
            selectIncident={selectIncident}
            selectedIncident={selectedIncident}
        />
        <IncidentTimeline key={selectedIncident?.id} incident={selectedIncident} {...ebpfTimeline} />

      </div>
      <OperatorActionRequired
            selectedIncident={selectedIncident}
            approveIncident={approveIncident}
            rejectIncident={rejectIncident}
            processingAction={processingAction}
      />
    </div>
  )
}
