import React from 'react'
import { ListFilter, Zap } from 'lucide-react'
import { PageHeader, ActionButton, Panel, PanelHeader } from '@/components/kit'
import ServicesTable from '@/components/process/ServicesTable'
import ProcessesTable from '../components/process/ProcessesTable'
import T0talProcesses from "../components/process/totalProcesses.jsx";
import Total_servieses from "../components/process/total_servieses.jsx";
import ProcessesStatus from "../components/process/ProcessesStatus.jsx";
import ServiceStatus from "../components/process/serviceStatus.jsx";

export default function ProcessPage() {
  return (
    <>
      <PageHeader
        title="Processes & Services Orchestration"
        description="Real-time kernel-level oversight of active sub-systems and binary executions."
        actions={
          <>
            <ActionButton icon={ListFilter}>Filters</ActionButton>
            <ActionButton variant="primary" icon={Zap}>Quick Actions</ActionButton>
          </>
        }
      />

      <div className="space-y-4">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Panel>
            <PanelHeader title="Processes Summary" />
            <div className="grid grid-cols-3 gap-2 p-4 pt-0">
              <div><T0talProcesses /></div>
              <div className="col-span-2"><ProcessesStatus /></div>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Services Summary" />
            <div className="grid grid-cols-3 gap-2 p-4 pt-0">
              <div><Total_servieses /></div>
              <div className="col-span-2"><ServiceStatus /></div>
            </div>
          </Panel>
        </div>
        <ProcessesTable />
        <ServicesTable/>
      </div>
    </>
  )
}
