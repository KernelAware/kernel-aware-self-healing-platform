import { Flame, OctagonAlert, TriangleAlert } from "lucide-react"
import { Panel } from "@/components/kit"
import { cn } from "@/utils/cn"
import { Radio } from "../wizardComponents"
import { updateDisk } from "./diskHelpers"

const SEVERITIES = [
  { id: "warning", icon: TriangleAlert, label: "Warning", desc: "Disk usage is approaching the configured limit.", note: "Recommended for early intervention.", className: "text-warning", border: "border-warning" },
  { id: "high", icon: OctagonAlert, label: "High", desc: "Disk capacity or I/O performance is significantly affecting the system.", note: "Impacts system performance.", className: "text-destructive", border: "border-destructive" },
  { id: "critical", icon: Flame, label: "Critical", desc: "Disk capacity is critically low or I/O performance is severely degraded.", note: "May cause service interruption.", className: "text-destructive", border: "border-destructive" },
]

export default function Step6Disk({ form, setForm }) {
  return (
    <Panel className="p-6">
      <div className="mb-6"><p className="font-mono text-xs uppercase tracking-widest text-primary font-bold">6. DISK SEVERITY</p><p className="text-xs text-muted-foreground mt-0.5">Set the impact level for this disk condition.</p></div>
      <div className="grid grid-cols-3 gap-4">
        {SEVERITIES.map(severity => <label key={severity.id} onClick={() => updateDisk(setForm, { severity: severity.id })} className={cn("flex flex-col rounded-lg border-2 p-4 cursor-pointer transition-all", form.severity === severity.id ? `${severity.border} bg-primary/5` : "border-border bg-secondary/5 hover:border-primary/30")}>
          <div className="flex items-center justify-between mb-3"><severity.icon className={cn("size-5", severity.className)} /><Radio checked={form.severity === severity.id} /></div>
          <p className={cn("text-sm font-bold", severity.className)}>{severity.label}</p><p className="text-[11px] text-foreground mt-1">{severity.desc}</p><p className="text-[11px] text-muted-foreground mt-1">{severity.note}</p>
        </label>)}
      </div>
    </Panel>
  )
}
