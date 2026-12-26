import { Flame, OctagonAlert, TriangleAlert } from "lucide-react"
import { Panel } from "@/components/kit"
import { cn } from "@/utils/cn"
import { Radio } from "./wizardComponents"

export default function Step6({ form, setForm }) {

          console.log(
    "CURRENT FORM - form 6:\n",
    JSON.stringify(form, null, 2)
  )

  const disk = form.monitorSource === "disk"
  const sevs = [
    { id:"warning",label:"Warning",icon:TriangleAlert,desc:disk ? "Disk condition requires attention." : "Needs attention",note:"Recommended for non-urgent issues.",ab:"border-warning",bb:"border-warning/40",abg:"bg-warning-soft",bbg:"bg-warning-soft/40",tc:"text-warning" },
    { id:"high",label:"High",icon:OctagonAlert,desc:disk ? "Disk resource usage or I/O performance may affect system operation." : "Affects system performance.",note:"Impacts system performance.",ab:"border-destructive",bb:"border-destructive/40",abg:"bg-destructive-soft",bbg:"bg-destructive-soft/35",tc:"text-destructive" },
    { id:"critical",label:"Critical",icon:Flame,desc:disk ? "Severe disk condition that may cause service or system impact." : "Service impact / Down.",note:"May cause service interruption.",ab:"border-destructive",bb:"border-destructive/50",abg:"bg-destructive-soft",bbg:"bg-destructive-soft/70",tc:"text-destructive" },
  ]
  return (
    <Panel className="p-6">
      <div className="mb-6"><p className="font-mono text-xs uppercase tracking-widest text-primary font-bold">6. {disk ? "DISK " : ""}SEVERITY</p><p className="text-xs text-muted-foreground mt-0.5">How severe is this condition?</p></div>
      <div className="grid grid-cols-3 gap-4">
        {sevs.map(s => (
          <label key={s.id} onClick={() => setForm(f => ({ ...f, severity: s.id }))}
            className={cn("flex flex-col rounded-lg border-2 p-4 cursor-pointer transition-all", form.severity === s.id ? s.ab+" "+s.abg : s.bb+" "+s.bbg)}>
            <div className="flex items-center justify-between mb-3"><s.icon className={cn("size-5", s.tc)} /><Radio checked={form.severity === s.id} /></div>
            <p className={cn("text-sm font-bold", s.tc)}>{s.label}</p>
            <p className="text-[11px] text-foreground mt-1">{s.desc}</p>
            <p className="text-[11px] text-muted-foreground mt-1">{s.note}</p>
          </label>
        ))}
      </div>
      <div className="mt-5 rounded-md border border-border bg-secondary/10 p-4">
        <p className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground mb-1 font-bold">Impact Preview</p>
        <p className="text-xs text-muted-foreground">This severity will create an incident and notify the appropriate teams.</p>
      </div>
    </Panel>
  )
}
